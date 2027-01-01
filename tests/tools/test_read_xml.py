"""Tests for read_xml: showing one part of a workbook's XML with secrets hidden."""

import asyncio
import os
import re
import zipfile
from collections.abc import Callable
from pathlib import Path

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp import state
from tableau_local_mcp.tools.read_xml import ReadXmlInput, _hide, read_xml
from tableau_local_mcp.workbook_io import _check_path

WORKBOOK = """<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource hasconnection='false' name='Parameters'>
      <column caption='Top' name='[Parameter 1]' />
    </datasource>
    <datasource caption='Sales' name='federated.sales'>
      <column caption='Amount' name='[Amount]' />
    </datasource>
  </datasources>
  <worksheets>
    <worksheet name='Sheet 1'>
      <table />
    </worksheet>
  </worksheets>
  <dashboards>
    <dashboard name='Dash'>
      <zones />
    </dashboard>
    <dashboard name='Tale' type='storyboard'>
      <story-points />
    </dashboard>
  </dashboards>
  <windows>
    <window name='Sheet 1' />
  </windows>
</workbook>
"""

SECRETS = """<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1' machine-id='S-FINGERPRINT'>
  <repository-location id='sales' path='/t/site?token=S-REPOSITORY' />
  <datasources>
    <datasource name='federated.sales'>
      <connection class='federated'>
        <named-connections>
          <named-connection caption='u:S-CAPTION@host' name='pg'>
            <connection class='postgres' dbname='sales' odbc-connect-string-extras='S-EXTRAS' one-time-sql='S-INITIALSQL' server='db.local' username='S-USER' />
          </named-connection>
        </named-connections>
      </connection>
      <_.fcp.SomeFeature.true...connection class='sqlserver' password='S-PREFIXED' />
      <_.fcp.SomeFeature.false...connection class='mysql' _.fcp.SomeFeature.false...password='S-FALSEATTR' />
      <extract>
        <connection class='hyper' dbname='C:/Users/S-FOLDER/data.hyper' password='S-EXTRACT' />
      </extract>
    </datasource>
  </datasources>
  <mapsources>
    <mapsource name='wms'>
      <connection class='OpenStreetMap' url-format='S-MAPKEY' />
    </mapsource>
  </mapsources>
  <extension>
    <instance-settings>
      <setting key='apiKey' value='S-SETTING' />
    </instance-settings>
  </extension>
  <customization name='c' value='S-CUSTOM' />
</workbook>
"""


def _show(path: Path | str, **fields: object) -> str:
    params = ReadXmlInput.model_validate({"file_path": str(path), **fields})
    reply: str = asyncio.run(read_xml(params))
    return reply


@pytest.fixture(params=["twb", "twbx"])
def book(request: pytest.FixtureRequest, tmp_path: Path) -> Path:
    """WORKBOOK as a .twb or inside a .twbx."""
    path = tmp_path / f"book.{request.param}"
    if request.param == "twb":
        path.write_text(WORKBOOK, encoding="utf-8")
    else:
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("book.twb", WORKBOOK)
    return path


@pytest.mark.parametrize(
    ("fields", "first", "inner"),
    [
        (
            {"worksheet_name": "Sheet 1"},
            "    <worksheet name='Sheet 1'>",
            "      <table />",
        ),
        (
            {"worksheet_name": "sheet 1"},
            "    <worksheet name='Sheet 1'>",
            "      <table />",
        ),
        (
            {"dashboard_name": "Dash"},
            "    <dashboard name='Dash'>",
            "      <zones />",
        ),
        (
            {"dashboard_name": "Tale"},
            "    <dashboard name='Tale' type='storyboard'>",
            "      <story-points />",
        ),
        (
            {"data_source_name": "Parameters"},
            "    <datasource hasconnection='false' name='Parameters'>",
            "      <column caption='Top' name='[Parameter 1]' />",
        ),
        (
            {"data_source_name": "Sales"},
            "    <datasource caption='Sales' name='federated.sales'>",
            "      <column caption='Amount' name='[Amount]' />",
        ),
        (
            {"data_source_name": "FEDERATED.SALES"},
            "    <datasource caption='Sales' name='federated.sales'>",
            "      <column caption='Amount' name='[Amount]' />",
        ),
        (
            {"part": "windows"},
            "  <windows>",
            "    <window name='Sheet 1' />",
        ),
    ],
)
def test_shows_one_part(
    book: Path, fields: dict[str, str], first: str, inner: str
) -> None:
    lines = _show(book, **fields).split("\n")
    assert lines[0] == first
    assert lines[1] == inner
    assert lines[2].strip().startswith("</")
    assert len(lines) == 3


@pytest.mark.parametrize(
    ("fields", "expected"),
    [
        ({"worksheet_name": "Nope"}, "Available: Sheet 1"),
        ({"dashboard_name": "Nope"}, "Available: Dash, Tale"),
        ({"data_source_name": "Nope"}, "Available: Parameters, Sales"),
        ({"part": "nope"}, "Parts: datasources, worksheets, dashboards, windows"),
    ],
)
def test_unknown_name_lists_what_exists(
    book: Path, fields: dict[str, str], expected: str
) -> None:
    with pytest.raises(ToolFailure, match=re.escape(expected)):
        _show(book, **fields)


@pytest.mark.parametrize(
    "fields", [{}, {"worksheet_name": "Sheet 1", "part": "windows"}]
)
def test_needs_exactly_one_part(book: Path, fields: dict[str, str]) -> None:
    with pytest.raises(
        ToolFailure,
        match="exactly one of worksheet_name, dashboard_name, data_source_name, part",
    ):
        _show(book, **fields)


def test_part_matches_prefixed_names(write_twb: Callable[[str], Path]) -> None:
    path = write_twb(
        "<workbook><_.fcp.X.true...thing a='1' /><thing a='2' /></workbook>"
    )
    assert _show(path, part="thing").split("\n") == [
        "  <_.fcp.X.true...thing a='1' />",
        "  <thing a='2' />",
    ]


def test_long_part_is_cut_and_continued(write_twb: Callable[[str], Path]) -> None:
    rows = "".join(f"<row n='{n}' />" for n in range(2000))
    path = write_twb(f"<workbook><data>{rows}</data></workbook>")

    # Lines 1 to 3 are the declaration, the blank line and <workbook>.
    lines = _show(path, part="data").split("\n")
    match = re.fullmatch(
        r"lines 4-(\d+) of 2005 shown; continue with first_line=(\d+)", lines[-1]
    )
    assert match, lines[-1]
    last, following = int(match[1]), int(match[2])
    assert following == last + 1
    assert len(lines) - 1 == last - 3
    assert len(lines) <= 900

    seen = lines[:-1]
    while True:
        lines = _show(path, part="data", first_line=following).split("\n")
        if not lines[-1].startswith("lines "):
            seen += lines
            break
        seen += lines[:-1]
        following = int(lines[-1].rpartition("=")[2])
    assert [line.strip() for line in seen[1:-1]] == [
        f"<row n='{n}' />" for n in range(2000)
    ]


def test_first_line_past_the_part_names_its_last_line(book: Path) -> None:
    with pytest.raises(ToolFailure, match=r"last line is \d+"):
        _show(book, part="windows", first_line=1000)


def test_one_line_file_is_shown_indented(write_twb: Callable[[str], Path]) -> None:
    path = write_twb("<workbook><windows><window name='A' /></windows></workbook>")
    assert _show(path, part="windows") == (
        "  <windows>\n    <window name='A' />\n  </windows>"
    )


def test_unsaved_edit_is_shown(book: Path) -> None:
    assert "unsaved" not in _show(book, worksheet_name="Sheet 1")
    tree = state.context.workbooks[_check_path(str(book))]
    tree.getroot().findall("./worksheets/worksheet")[0].set("edited", "yes")

    lines = _show(book, worksheet_name="Sheet 1").split("\n")
    assert lines[0] == "Includes unsaved edits."
    assert lines[1] == "    <worksheet edited='yes' name='Sheet 1'>"

    os.remove(book)
    assert _show(book, worksheet_name="Sheet 1").split("\n") == lines


@pytest.mark.parametrize(
    "fields",
    [
        {"data_source_name": "federated.sales"},
        {"part": "mapsources"},
        {"part": "extension"},
        {"part": "customization"},
        {"part": "repository-location"},
    ],
)
def test_secrets_are_hidden(
    write_twb: Callable[[str], Path], fields: dict[str, str]
) -> None:
    reply = _show(write_twb(SECRETS), **fields)
    assert "S-" not in reply
    assert "(hidden)" in reply


def test_hiding_keeps_names_and_allowed_values(
    write_twb: Callable[[str], Path],
) -> None:
    reply = _show(write_twb(SECRETS), data_source_name="federated.sales")
    for kept in (
        "class='postgres'",
        "server='db.local'",
        "dbname='sales'",
        "dbname='data.hyper'",
        "password='(hidden)'",
        "username='(hidden)'",
        "one-time-sql='(hidden)'",
        "caption='(hidden)'",
        "_.fcp.SomeFeature.false...password='(hidden)'",
    ):
        assert kept in reply


def test_fingerprint_values_are_hidden() -> None:
    """The fingerprint sits on the root, which no part shows, so _hide is checked."""
    root = etree.fromstring("<workbook machine-id='S-ID' version='18.1' />")
    _hide(root)
    assert root.get("machine-id") == "(hidden)"
    assert root.get("version") == "18.1"


def test_over_long_line_is_named(write_twb: Callable[[str], Path]) -> None:
    path = write_twb(f"<workbook><a v='{'x' * 5000}' /></workbook>")
    lines = _show(path, part="a").split("\n")
    assert lines[0] == (
        "Line 4 is over 4,000 characters: the rest of it after the first 4,000 "
        "characters is cut off and first_line can't show it."
    )
    assert len(lines) == 2


@pytest.mark.parametrize(
    ("search", "expected"),
    [
        ("nowhere", ["No matches for 'nowhere'."]),
        (
            "STORY-points",
            [
                "1 match for 'STORY-points':",
                "dashboard Tale, line 22: <story-points />",
            ],
        ),
        (
            "sheet 1",
            [
                "2 matches for 'sheet 1':",
                "worksheet Sheet 1, line 13: <worksheet name='Sheet 1'>",
                "windows, line 26: <window name='Sheet 1' />",
            ],
        ),
        (
            "caption=",
            [
                "3 matches for 'caption=':",
                "data source Parameters, line 6: <column caption='Top' "
                "name='[Parameter 1]' />",
                "data source Sales, line 8: <datasource caption='Sales' "
                "name='federated.sales'>",
                "data source Sales, line 9: <column caption='Amount' "
                "name='[Amount]' />",
            ],
        ),
        (
            "version=",
            [
                "2 matches for 'version=':",
                "workbook, line 1: <?xml version='1.0' encoding='utf-8' ?>",
                "workbook, line 3: <workbook version='18.1'>",
            ],
        ),
    ],
)
def test_search(book: Path, search: str, expected: list[str]) -> None:
    assert _show(book, search=search).split("\n") == expected


def test_search_text_is_not_stripped(book: Path) -> None:
    assert _show(book, search="Sheet 1 ") == "No matches for 'Sheet 1 '."


def test_search_within_a_part(book: Path) -> None:
    assert _show(book, search="sheet 1", part="windows").split("\n") == [
        "1 match for 'sheet 1':",
        "windows, line 26: <window name='Sheet 1' />",
    ]


def test_search_of_unsaved_edit_says_so(book: Path) -> None:
    _show(book, part="windows")
    tree = state.context.workbooks[_check_path(str(book))]
    tree.getroot().findall("./worksheets/worksheet")[0].set("edited", "yes")

    assert _show(book, search="edited").split("\n")[:2] == [
        "Includes unsaved edits.",
        "1 match for 'edited':",
    ]


def test_search_finds_escaped_text(write_twb: Callable[[str], Path]) -> None:
    path = write_twb(
        "<workbook><a v='&quot;West&quot;&#10;&#9;&quot;East&quot;' /></workbook>"
    )
    assert _show(path, search='"west"').split("\n") == [
        "1 match for '\"west\"':",
        'a, line 4: <a v=\'"West"  "East"\' />',
    ]
    assert _show(path, search="&quot;West").startswith("1 match ")


@pytest.mark.parametrize("filler", ["x", "ß"])
def test_search_shortens_a_long_line_around_the_hit(
    write_twb: Callable[[str], Path], filler: str
) -> None:
    value = f"{filler * 500}NEEDLE{filler * 500}"
    path = write_twb(f"<workbook><a v='{value}' /></workbook>")

    shown = _show(path, search="needle").split("\n")[1].removeprefix("a, line 4: ")

    assert "NEEDLE" in shown
    assert shown.startswith("…")
    assert shown.endswith("…")
    assert len(shown) == 202


def test_long_search_is_cut_and_continued(
    write_twb: Callable[[str], Path],
) -> None:
    rows = "".join(f"<row n='{n}' />" for n in range(2000))
    path = write_twb(f"<workbook><data>{rows}</data></workbook>")

    lines = _show(path, search="<row").split("\n")
    seen: list[str] = []
    while lines[-1].startswith(f"{len(lines) - 2} of 2000 matches shown; "):
        assert lines[0] == "2000 matches for '<row':"
        assert len(lines) <= 900
        seen += lines[1:-1]
        following = int(lines[-1].rpartition("first_line=")[2])
        lines = _show(path, search="<row", first_line=following).split("\n")
    seen += lines[1:]

    assert seen == [f"data, line {n + 5}: <row n='{n}' />" for n in range(2000)]


def test_search_with_first_line_past_the_last_hit(book: Path) -> None:
    assert _show(book, search="sheet 1", first_line=1000) == (
        "2 matches for 'sheet 1', none from line 1000 on."
    )


def test_thumbnails_are_not_searched(write_twb: Callable[[str], Path]) -> None:
    path = write_twb(
        "<workbook><thumbnails><thumbnail name='needle'>needle</thumbnail>"
        "</thumbnails></workbook>"
    )
    assert _show(path, search="needle") == "No matches for 'needle'."


@pytest.mark.parametrize(
    "secret",
    sorted(set(re.findall(r"S-[A-Z]+", SECRETS))),
)
def test_search_finds_no_hidden_secret(
    write_twb: Callable[[str], Path], secret: str
) -> None:
    assert _show(write_twb(SECRETS), search=secret) == f"No matches for '{secret}'."


def test_hit_line_is_shown_first_by_its_part(book: Path) -> None:
    hit = _show(book, search="<zones").split("\n")[1]
    match = re.fullmatch(r"dashboard (.+), line (\d+): (.+)", hit)
    assert match, hit

    lines = _show(book, dashboard_name=match[1], first_line=int(match[2])).split("\n")

    assert lines[0].strip() == match[3]


def test_file_and_cached_tree_stay_unchanged(write_twb: Callable[[str], Path]) -> None:
    path = write_twb(SECRETS)
    data = path.read_bytes()
    _show(path, data_source_name="federated.sales")
    tree = state.context.workbooks[_check_path(str(path))]
    assert etree.tostring(tree) == etree.tostring(etree.fromstring(data))
    assert path.read_bytes() == data
