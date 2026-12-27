"""A file only huge_tree can read is a warning: the server's parser refuses it.

Where libxml2 draws its 10,000,000-character limit depends on its version: 2.11 refuses
long attribute values and leaves text in one piece alone, 2.14 the other way round. So
the tests ask the plain parser what this libxml2 refuses, and never match its wording.
"""

from pathlib import Path

import pytest
from check_samples import Damage, sample_xml, write_sample
from lxml import etree

from tableau_local_mcp.checks.findings import Finding
from tableau_local_mcp.checks.read import read_twb
from tableau_local_mcp.checks.run import check_file

# Over libxml2's 10,000,000-character limit; built here, never committed
BIG = "x" * 10_000_001
THUMBNAIL = "<thumbnail height='248' name='Sheet 1' width='288'>"
CAPTION = "caption='demo'"
END = "</workbook>"
REFUSED = "the server can't read this file: "


def _kinds(found: list[Finding], kind: str) -> list[Finding]:
    return [f for f in found if f.kind == kind]


def _plain_parser_refuses(path: Path) -> bool:
    """Return whether lxml without huge_tree refuses the workbook XML in path."""
    try:
        etree.fromstring(read_twb(path), etree.XMLParser(huge_tree=False))
    except etree.XMLSyntaxError:
        return True
    return False


def _assert_refused(found: list[Finding]) -> None:
    (finding,) = _kinds(found, "server-refuses")
    assert finding.severity == "warning"
    assert finding.owner == "workbook"
    assert finding.message.startswith(REFUSED)
    assert finding.message[len(REFUSED) :].strip()
    assert _kinds(found, "unreadable") == []


@pytest.mark.parametrize(
    ("old", "new"),
    [
        (THUMBNAIL, f"{THUMBNAIL}<![CDATA[{BIG}]]>"),
        (END, f"<!--{BIG}-->{END}"),
        # Joined with the thumbnail's line-broken text into one node over the limit
        (THUMBNAIL, f"{THUMBNAIL}{BIG}"),
    ],
    ids=["cdata", "comment", "joined-text"],
)
def test_value_over_the_limit_is_a_warning(damage: Damage, old: str, new: str) -> None:
    _assert_refused(check_file(damage((old, new))))


def _one_piece_text(tmp_path: Path) -> Path:
    # The whole thumbnail text in one piece, so libxml2 has nothing to join
    xml = sample_xml()
    start = xml.index(THUMBNAIL) + len(THUMBNAIL)
    end = xml.index("</thumbnail>", start)
    return write_sample(tmp_path / "copy.twbx", xml[:start] + BIG + xml[end:])


@pytest.mark.parametrize("case", ["attribute", "one-piece-text"])
def test_value_some_libxml2_versions_read(
    damage: Damage, tmp_path: Path, case: str
) -> None:
    if case == "attribute":
        path = damage((CAPTION, f"caption='{BIG}'"))
    else:
        path = _one_piece_text(tmp_path)
    found = check_file(path)
    if _plain_parser_refuses(path):
        _assert_refused(found)
    else:
        assert found == []


def test_broken_xml_is_unreadable(damage: Damage) -> None:
    found = check_file(damage((END, "")))
    (finding,) = found
    assert finding.severity == "problem"
    assert finding.kind == "unreadable"
    assert _kinds(found, "server-refuses") == []


def test_broken_xml_with_a_big_value_names_the_first_reason(tmp_path: Path) -> None:
    path = tmp_path / "broken.twb"
    path.write_text(f"<workbook caption='{BIG}'>", encoding="utf-8")
    (finding,) = check_file(path)
    assert finding.kind == "unreadable"
    try:
        etree.fromstring(path.read_bytes(), etree.XMLParser(huge_tree=False))
    except etree.XMLSyntaxError as error:
        assert finding.message == f"can't read the file: {error.msg}"
    else:
        pytest.fail("the broken file parsed")
