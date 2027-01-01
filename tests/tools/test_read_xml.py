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


def test_file_and_cached_tree_stay_unchanged(write_twb: Callable[[str], Path]) -> None:
    path = write_twb(SECRETS)
    data = path.read_bytes()
    _show(path, data_source_name="federated.sales")
    tree = state.context.workbooks[_check_path(str(path))]
    assert etree.tostring(tree) == etree.tostring(etree.fromstring(data))
    assert path.read_bytes() == data
