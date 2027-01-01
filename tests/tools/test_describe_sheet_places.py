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
