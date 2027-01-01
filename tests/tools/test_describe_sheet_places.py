"""describe_workbook with a name: where and how a worksheet is shown."""

from collections.abc import Callable
from pathlib import Path

import pytest

from tableau_local_mcp.tools.describe_workbook import (
    DescribeWorkbookInput,
    describe_workbook,
)

_FITS = ["fit-width", "fit-height", "entire-view"]

_ZONE_LINE = "3 worksheet Sheet 1 0,0 100000×100000"
_OWN_TAB = "fit in its own tab: "


def _workbook(sheet_zoom: str = "", board_zoom: str = "") -> str:
    """One worksheet on dashboard D, with a zoom type in its tab or on D; "" for none."""
    tab = f"<zoom type='{sheet_zoom}' />" if sheet_zoom else ""
    board = f"<zoom type='{board_zoom}' />" if board_zoom else ""
    return f"""<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources />
  <worksheets>
    <worksheet name='Sheet 1'>
      <table><view /><rows /><cols /></table>
    </worksheet>
  </worksheets>
  <dashboards>
    <dashboard name='D'>
      <size maxheight='900' maxwidth='1200' minheight='900' minwidth='1200' />
      <zones>
        <zone h='100000' id='3' name='Sheet 1' w='100000' x='0' y='0' />
      </zones>
    </dashboard>
  </dashboards>
  <windows>
    <window class='worksheet' name='Sheet 1'>
      <viewpoint>{tab}</viewpoint>
    </window>
    <window class='dashboard' name='D'>
      <viewpoints><viewpoint name='Sheet 1'>{board}</viewpoint></viewpoints>
    </window>
  </windows>
</workbook>
"""


@pytest.fixture
def describe(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> Callable[[str, str], list[str]]:
    """Return the reply's lines of describe_workbook for a workbook XML and a name."""

    def _describe(xml: str, name: str) -> list[str]:
        reply = run_tool(
            describe_workbook,
            DescribeWorkbookInput,
            file_path=str(write_twb(xml)),
            sheet_name=name,
        )
        return reply.splitlines()

    return _describe


@pytest.mark.parametrize("fit", _FITS)
def test_sheet_fit_is_named(
    describe: Callable[[str, str], list[str]], fit: str
) -> None:
    assert _OWN_TAB + fit in describe(_workbook(sheet_zoom=fit), "Sheet 1")


@pytest.mark.parametrize("fit", _FITS)
def test_dashboard_fit_ends_the_item_line(
    describe: Callable[[str, str], list[str]], fit: str
) -> None:
    assert f"{_ZONE_LINE} {fit}" in describe(_workbook(board_zoom=fit), "D")


@pytest.mark.parametrize("zoom", ["", "standard", "unknown"])
def test_default_or_unknown_zoom_names_no_fit(
    describe: Callable[[str, str], list[str]], zoom: str
) -> None:
    xml = _workbook(sheet_zoom=zoom, board_zoom=zoom)
    assert not any(line.startswith(_OWN_TAB) for line in describe(xml, "Sheet 1"))
    assert _ZONE_LINE in describe(xml, "D")


def test_sheet_fit_and_dashboard_fit_stay_apart(
    describe: Callable[[str, str], list[str]],
) -> None:
    assert _ZONE_LINE in describe(_workbook(sheet_zoom="entire-view"), "D")
    lines = describe(_workbook(board_zoom="entire-view"), "Sheet 1")
    assert not any(line.startswith(_OWN_TAB) for line in lines)


def _places_workbook(
    *,
    view: str = "",
    rows: str = "",
    cols: str = "",
    encodings: str = "",
    boards: str = "",
) -> str:
    """One worksheet with the given shelves and view content, and the given boards."""
    calcs = "".join(
        f"<column caption='{caption}' name='[Calculation_{caption}]' role='measure' "
        f"datatype='real'><calculation class='tableau' formula='{formula}' /></column>"
        for caption, formula in [
            ("Shelf", "1"),
            ("Mark", "2"),
            ("Filter", "3"),
            ("Sort", "4"),
            ("Values", "5"),
            ("Running", "RUNNING_SUM(SUM([Amount]))"),
            ("ShelfSort", "6"),
            ("Inner", "7"),
            ("Outer", "[Calculation_Inner] + 1"),
            ("Replaced", "8"),
        ]
    )
    return f"""<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource name='Parameters'>
      <column name='[Parameter 1]' role='measure' datatype='integer'>
        <calculation class='tableau' formula='1' />
      </column>
    </datasource>
    <datasource name='ds'>
      <column name='[Amount]' role='measure' datatype='real' />
      <column name='[Region]' role='dimension' datatype='string' />
      <column name='[Same]' caption='Same' role='measure' datatype='real'>
        <calculation class='tableau' formula='9' />
      </column>
      <column name='[Amount (bin)]' role='dimension' datatype='integer'>
        <calculation class='bin' formula='[Amount]' />
      </column>
      <column name='[Region (group)]' role='dimension' datatype='string'>
        <calculation class='categorical-bin' column='[Region]' />
      </column>
      {calcs}
    </datasource>
  </datasources>
  <worksheets>
    <worksheet name='Sheet 1'>
      <table>
        <view>
          <datasources><datasource name='ds' /></datasources>
          <datasource-dependencies datasource='ds'>
            <column name='[Calculation_Replaced]' role='measure' datatype='real' />
            <column-instance column='[Calculation_Replaced]' derivation='Sum'
              name='[sum:Calculation_Replaced:qk]' />
          </datasource-dependencies>
          {view}
        </view>
        <panes><pane><encodings>{encodings}</encodings></pane></panes>
        <rows>{rows}</rows>
        <cols>{cols}</cols>
      </table>
    </worksheet>
  </worksheets>
  <dashboards>{boards}</dashboards>
</workbook>
"""


def _board(name: str, sheet: str = "Sheet 1") -> str:
    return (
        f"<dashboard name='{name}'><zones>"
        f"<zone h='100000' id='3' name='{sheet}' w='100000' x='0' y='0' />"
        "</zones></dashboard>"
    )


def _story(name: str, captured: str) -> str:
    return (
        f"<dashboard name='{name}' type='storyboard'><zones><zone id='2'>"
        "<flipboard><story-points>"
        f"<story-point captured-sheet='{captured}' />"
        "</story-points></flipboard></zone></zones></dashboard>"
    )


@pytest.mark.parametrize(
    ("boards", "expected"),
    [
        ("", "dashboards: none"),
        (_board("Overview"), "dashboards (1): Overview"),
        (_board("Overview") + _board("Detail"), "dashboards (2): Overview, Detail"),
    ],
)
def test_dashboards_of_a_sheet_are_named(
    describe: Callable[[str, str], list[str]], boards: str, expected: str
) -> None:
    lines = describe(_places_workbook(boards=boards), "Sheet 1")
    assert expected in lines
    assert not any(line.startswith("stories") for line in lines)


def test_story_showing_the_sheet_is_named(
    describe: Callable[[str, str], list[str]],
) -> None:
    boards = (
        _board("Overview")
        + _story("Direct", "Sheet 1")
        + _story("Through dashboard", "Overview")
    )
    lines = describe(_places_workbook(boards=boards), "Sheet 1")
    assert "dashboards (1): Overview" in lines
    assert "stories (1): Direct" in lines


def test_sheet_without_view_names_its_dashboards(
    describe: Callable[[str, str], list[str]],
) -> None:
    xml = (
        "<?xml version='1.0' encoding='utf-8'?>\n<workbook><datasources />"
        "<worksheets><worksheet name='Sheet 1' /></worksheets>"
        f"<dashboards>{_board('Overview')}</dashboards></workbook>"
    )
    lines = describe(xml, "Sheet 1")
    assert "dashboards (1): Overview" in lines


def _calculated(lines: list[str]) -> str:
    """Return the calculated fields text of a reply, its wrapped lines joined."""
    start = next(i for i, ln in enumerate(lines) if ln.startswith("calculated"))
    return " ".join(line.strip() for line in lines[start:])


def test_calculated_fields_are_marked_wherever_they_are_placed(
    describe: Callable[[str, str], list[str]],
) -> None:
    xml = _places_workbook(
        rows="[ds].[sum:Calculation_Shelf:qk]",
        cols="[ds].[Multiple Values] + [ds].[usr:Calculation_Running:qk]",
        encodings=(
            "<color column='[ds].[sum:Calculation_Mark:qk]' />"
            "<tooltip column='[ds].[sum:Calculation_Shelf:qk]' />"
        ),
        view=(
            "<filter class='quantitative' column='[ds].[sum:Calculation_Filter:qk]' />"
            "<filter class='categorical' column='[ds].[:Measure Names]'>"
            "<groupfilter function='member' level='[:Measure Names]' "
            "member='&quot;[ds].[sum:Calculation_Values:qk]&quot;' /></filter>"
            "<computed-sort column='[ds].[none:Region:nk]' direction='ASC' "
            "using='[ds].[sum:Calculation_Sort:qk]' />"
        ),
    )
    text = _calculated(describe(xml, "Sheet 1"))
    assert text.startswith("calculated fields (6): ")
    for name in ["Shelf", "Mark", "Filter", "Sort", "Values", "Running"]:
        assert text.count(f"{name} (Calculation_{name})") == 1
    assert text.endswith("; formula: list_fields with field_name")


def test_field_of_a_shelf_sort_is_marked(
    describe: Callable[[str, str], list[str]],
) -> None:
    xml = _places_workbook(
        view=(
            "<shelf-sorts><shelf-sort-v2 dimension-to-sort='[ds].[none:Region:nk]' "
            "direction='DESC' "
            "measure-to-sort-by='[ds].[sum:Calculation_ShelfSort:qk]' "
            "shelf='rows' /></shelf-sorts>"
        )
    )
    assert (
        "calculated fields (1): ShelfSort (Calculation_ShelfSort); "
        "formula: list_fields with field_name"
    ) in describe(xml, "Sheet 1")


def test_calculated_field_named_like_its_caption_is_named_once(
    describe: Callable[[str, str], list[str]],
) -> None:
    xml = _places_workbook(rows="[ds].[sum:Same:qk]")
    assert (
        "calculated fields (1): Same; formula: list_fields with field_name"
    ) in describe(xml, "Sheet 1")


def test_other_fields_are_not_marked(
    describe: Callable[[str, str], list[str]],
) -> None:
    xml = _places_workbook(
        rows="[ds].[sum:Amount:qk] / [ds].[none:Amount (bin):ok]",
        cols="[ds].[none:Region (group):nk] / [Parameters].[Parameter 1]",
        encodings="<color column='[ds].[none:Region:nk]' />",
    )
    lines = describe(xml, "Sheet 1")
    assert not any(line.startswith("calculated") for line in lines)


def test_field_used_only_inside_a_formula_is_not_marked(
    describe: Callable[[str, str], list[str]],
) -> None:
    xml = _places_workbook(rows="[ds].[sum:Calculation_Outer:qk]")
    assert (
        "calculated fields (1): Outer (Calculation_Outer); "
        "formula: list_fields with field_name"
    ) in describe(xml, "Sheet 1")
