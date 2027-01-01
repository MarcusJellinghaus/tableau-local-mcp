"""Tests for writing a workbook tree in Tableau's XML style and the content check."""

from collections.abc import Callable
from io import BytesIO

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp import twb_writer
from tableau_local_mcp.twb_writer import (
    indent_copy,
    numbered_text,
    serialize,
    source_newline,
    workbook_bytes,
    xml_parser,
)

_TABLEAU_STYLE = """<?xml version='1.0' encoding='utf-8' ?>

<!-- build 20241.24.0312.0830                               -->
<workbook original-version='18.1' source-build='2024.1.0 (20241.24.0312.0830)' source-platform='win' version='18.1' xmlns:user='http://www.tableausoftware.com/xml/user'>
  <document-format-change-manifest>
    <AutoCreateAndUpdateDSDPhoneLayouts />
  </document-format-change-manifest>
  <datasources>
    <datasource caption='Sales &quot;EU&quot; – Café' inline='true' name='federated.1'>
      <column caption='Größe' datatype='real' name='[Calc]' role='measure' type='quantitative'>
        <calculation class='tableau' formula='[A] * 2' />
      </column>
    </datasource>
  </datasources>
  <worksheets>
    <worksheet name='Sheet 1'>
      <layout-options>
        <title>
          <formatted-text>
            <run>Total &quot;x&quot; – Ü</run>
          </formatted-text>
        </title>
      </layout-options>
      <table>
        <view>
          <datasources />
        </view>
      </table>
    </worksheet>
  </worksheets>
</workbook>
"""


def _parse(src: bytes) -> etree._ElementTree:
    return etree.parse(BytesIO(src), xml_parser())


def _c14n(tree: etree._ElementTree) -> bytes:
    return etree.tostring(tree, method="c14n2")


def _round_trip(src: bytes) -> etree._ElementTree:
    """Parse, write and parse again; the content must equal the parsed source."""
    tree = _parse(src)
    reparsed = _parse(workbook_bytes(tree, src))
    assert _c14n(reparsed) == _c14n(tree)
    return reparsed


@pytest.mark.parametrize("newline", ["\n", "\r\n"])
def test_tableau_style_is_written_byte_identical(newline: str) -> None:
    src = _TABLEAU_STYLE.replace("\n", newline).encode("utf-8")
    assert workbook_bytes(_parse(src), src) == src


def test_source_newline() -> None:
    assert source_newline(b"<?xml?>\r\n<a />\r\n") == "\r\n"
    assert source_newline(b"<?xml?>\n<a />\r\n") == "\n"
    assert source_newline(b"<a />") == "\n"


def test_attributes_sorted_with_xmlns_last() -> None:
    src = b"<a z='1' xmlns='urn:x' xmlns:p='urn:p' p:k='3' b='2' />"
    data = serialize(_parse(src), "\n")
    assert data == (
        b"<?xml version='1.0' encoding='utf-8' ?>\n\n"
        b"<a b='2' p:k='3' z='1' xmlns='urn:x' xmlns:p='urn:p' />\n"
    )


def test_new_sub_element_is_indented_on_its_own_line() -> None:
    src = (
        b"<workbook>\n  <worksheets>\n    <worksheet name='A' />\n"
        b"  </worksheets>\n</workbook>\n"
    )
    tree = _parse(src)
    worksheets = tree.getroot().find("worksheets")
    assert worksheets is not None
    etree.SubElement(worksheets, "worksheet", name="B")
    etree.SubElement(tree.getroot(), "windows")
    assert workbook_bytes(tree, src) == (
        b"<?xml version='1.0' encoding='utf-8' ?>\n\n"
        b"<workbook>\n  <worksheets>\n    <worksheet name='A' />\n"
        b"    <worksheet name='B' />\n  </worksheets>\n  <windows />\n</workbook>\n"
    )


def test_removing_the_only_child_gives_a_self_closing_tag() -> None:
    src = (
        b"<workbook>\n  <worksheets>\n    <worksheet name='A' />\n"
        b"  </worksheets>\n</workbook>\n"
    )
    tree = _parse(src)
    worksheets = tree.getroot().find("worksheets")
    assert worksheets is not None
    worksheets.remove(worksheets[0])
    assert workbook_bytes(tree, src) == (
        b"<?xml version='1.0' encoding='utf-8' ?>\n\n"
        b"<workbook>\n  <worksheets />\n</workbook>\n"
    )


def test_indent_copy_leaves_the_tree_unchanged() -> None:
    src = b"<a><b /></a>"
    tree = _parse(src)
    indented = indent_copy(tree)
    assert etree.tostring(tree) == b"<a><b/></a>"
    assert etree.tostring(indented) == b"<a>\n  <b/>\n</a>"


def test_line_breaks_in_formula_attribute_kept() -> None:
    formula = "IF [A] THEN 1\r\nELSE 2\nEND"
    src = (
        b"<workbook>\n  <calculation class='tableau' "
        b"formula='IF [A] THEN 1&#13;&#10;ELSE 2&#10;END' />\n</workbook>\n"
    )
    reparsed = _round_trip(src)
    calc = reparsed.getroot().find("calculation")
    assert calc is not None
    assert calc.get("formula") == formula


def test_special_characters_in_attributes_kept() -> None:
    src = (
        b'<workbook>\n  <column caption="it\'s &quot;x&quot; &lt; &amp; y" '
        b"name='a&#9;b' />\n</workbook>\n"
    )
    reparsed = _round_trip(src)
    column = reparsed.getroot().find("column")
    assert column is not None
    assert column.get("caption") == 'it\'s "x" < & y'
    assert column.get("name") == "a\tb"


def test_cdata_kept_as_text() -> None:
    src = b"<workbook>\n  <a><![CDATA[x < y & z]]></a>\n</workbook>\n"
    reparsed = _round_trip(src)
    assert reparsed.getroot()[0].text == "x < y & z"


def test_comments_and_pis_around_the_root_kept() -> None:
    src = (
        b"<?xml version='1.0' encoding='utf-8' ?>\n\n"
        b"<!-- one -->\n<?pi data?>\n<!-- two -->\n<workbook />\n<!-- after -->\n"
    )
    tree = _parse(src)
    assert workbook_bytes(tree, src) == src


def test_run_with_a_single_space_kept() -> None:
    src = b"<workbook>\n  <formatted-text>\n    <run> </run>\n  </formatted-text>\n</workbook>\n"
    reparsed = _round_trip(src)
    run = reparsed.getroot().find(".//run")
    assert run is not None
    assert run.text == " "


def test_run_with_only_a_line_break_kept() -> None:
    src = b"<workbook>\n  <formatted-text>\n    <run>\n</run>\n  </formatted-text>\n</workbook>\n"
    reparsed = _round_trip(src)
    run = reparsed.getroot().find(".//run")
    assert run is not None
    assert run.text == "\n"


def test_mixed_content_kept() -> None:
    src = b"<workbook>\n  <p>Hello <b>bold</b> world<i/></p>\n</workbook>\n"
    tree = _parse(src)
    assert workbook_bytes(tree, src) == (
        b"<?xml version='1.0' encoding='utf-8' ?>\n\n"
        b"<workbook>\n  <p>Hello <b>bold</b> world<i /></p>\n</workbook>\n"
    )


def test_thumbnail_text_kept() -> None:
    src = (
        b"<workbook>\n  <thumbnails>\n"
        b"    <thumbnail height='192' name='Sheet 1' width='192'>\n"
        b"      iVBORw0KGgoAAAANSUhEUgAAAMAAAADACAYAAABS3GwH\n"
        b"      AAAAAElFTkSuQmCC\n"
        b"    </thumbnail>\n  </thumbnails>\n</workbook>\n"
    )
    tree = _parse(src)
    thumbnail = tree.getroot().find(".//thumbnail")
    assert thumbnail is not None
    text = thumbnail.text
    reparsed = _round_trip(src)
    kept = reparsed.getroot().find(".//thumbnail")
    assert kept is not None
    assert kept.text == text


def _change_attribute(
    original: Callable[[etree._ElementTree, str], bytes],
) -> Callable[[etree._ElementTree, str], bytes]:
    def patched(tree: etree._ElementTree, newline: str) -> bytes:
        return original(tree, newline).replace(b"[A] * 2", b"[A] * 3")

    return patched


def _cut_before_root_end(
    original: Callable[[etree._ElementTree, str], bytes],
) -> Callable[[etree._ElementTree, str], bytes]:
    def patched(tree: etree._ElementTree, newline: str) -> bytes:
        data = original(tree, newline)
        return data[: data.rindex(b"</workbook>")]

    return patched


@pytest.mark.parametrize("patch", [_change_attribute, _cut_before_root_end])
def test_content_check_refuses_changed_output(
    monkeypatch: pytest.MonkeyPatch,
    patch: Callable[
        [Callable[[etree._ElementTree, str], bytes]],
        Callable[[etree._ElementTree, str], bytes],
    ],
) -> None:
    src = _TABLEAU_STYLE.encode("utf-8")
    tree = _parse(src)
    monkeypatch.setattr(twb_writer, "serialize", patch(twb_writer.serialize))
    with pytest.raises(ToolFailure, match="nothing was written"):
        workbook_bytes(tree, src)


def test_missing_namespace_prefix_is_a_bug_not_a_tool_failure() -> None:
    """A name whose namespace has no prefix in scope can't come from a parsed file."""
    with pytest.raises(ValueError, match="No namespace prefix") as info:
        twb_writer._qname("{urn:x}a", {}, attribute=False)
    assert not isinstance(info.value, ToolFailure)


_SPANS_SOURCE = (
    b"<?xml version='1.0' encoding='utf-8' ?>\n\n"
    b"<!-- build -->\n"
    b"<workbook>\n"
    b"  <empty a='1&#10;2' />\n"
    b"  <outer>\n"
    b"    <inner>one\ntwo\nthree</inner>\n"
    b"    <run>\n</run>\n"
    b"  </outer>\n"
    b"</workbook>\n"
    b"<!-- after -->\n"
)


def test_numbered_text_lines_are_the_written_file() -> None:
    tree = _parse(_SPANS_SOURCE)
    lines, _ = numbered_text(tree)
    assert "".join(f"{line}\n" for line in lines).encode() == serialize(tree, "\n")


def test_numbered_text_spans_each_element() -> None:
    tree = _parse(_SPANS_SOURCE)
    lines, spans = numbered_text(tree)
    root = tree.getroot()
    found = {str(element.tag): span for element, span in spans.items()}
    assert set(found) == {"workbook", "empty", "outer", "inner", "run"}
    for element in root.iter("*"):
        first, last = spans[element]
        assert lines[first - 1].lstrip().startswith(f"<{element.tag}")
        assert lines[last - 1].endswith(("/>", f"</{element.tag}>"))
    assert found["empty"][0] == found["empty"][1]
    assert found["inner"][1] - found["inner"][0] == 2
    assert found["run"][1] - found["run"][0] == 1
    assert found["outer"] == (found["inner"][0] - 1, found["run"][1] + 1)
    assert found["workbook"] == (4, len(lines) - 1)
