"""An unsized blank in a column fills the rest beside legends and filter cards.

A column holding content (legends, filter cards, texts) but no free child with a
sheet lets its last unsized blank fill the rest, without a fixed size. Fixed at
the whole remaining height, the blank would squeeze the legends and cards.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp import state
from tableau_local_mcp.dashboard_sizing import Child, Size, _plan
from tableau_local_mcp.tools.dashboard_tree import (
    BuildLayoutTreeInput,
    tableau_build_layout_tree,
)
from tableau_local_mcp.tools.dashboards import (
    ModifyDashboardInput,
    tableau_modify_dashboard,
)
from tableau_local_mcp.workbook_io import _check_path
from tableau_local_mcp.xml_order import _zone_kind

RunTool = Callable[..., str]
WriteTwb = Callable[[str], Path]

_SHARE_NOTE = "fixed at their share"
_LEGEND = Child("color-legend", None, False)
_FILTER = Child("filter", None, False)
_BLANK = Child("blank", None, False)


@pytest.mark.parametrize(
    "children",
    [
        [_LEGEND, _FILTER, _BLANK],
        [_BLANK, _LEGEND, _FILTER],
        [_LEGEND, _BLANK, _FILTER],
        [_FILTER, _BLANK],
    ],
    ids=["below", "above", "between", "below_one_filter"],
)
def test_a_blank_in_a_column_of_content_fills_the_rest(children: list[Child]) -> None:
    plan = _plan("vert", children, 900, exact=False)

    assert plan.kept_free == children.index(_BLANK)
    assert plan.fixed == [None] * len(children)
    assert not any(_SHARE_NOTE in note for note in plan.notes)


def test_of_two_blanks_only_the_last_fills_the_rest() -> None:
    plan = _plan("vert", [_LEGEND, _BLANK, _FILTER, _BLANK], 900, exact=False)

    assert plan.kept_free == 3
    assert plan.fixed == [None, 450, None, None]


def test_a_blank_in_a_row_stays_fixed() -> None:
    legend = Child("color-legend", Size(200, "px"), False)
    plan = _plan("horz", [legend, _BLANK], 900, exact=False)

    assert plan.kept_free is None
    assert plan.fixed == [200, 700]


def test_a_free_worksheet_stays_the_child_that_fills_the_rest() -> None:
    sheet = Child("worksheet", None, True)
    plan = _plan("vert", [sheet, _LEGEND, _BLANK], 900, exact=False)

    assert plan.kept_free == 0
    assert plan.fixed == [None, None, 450]


def _zones(path: Path) -> list[etree._Element]:
    root = state.context.workbooks[_check_path(str(path))].getroot()
    board = root.find("./dashboards/dashboard[@name='Dash']")
    assert board is not None
    zones = board.find("zones")
    assert zones is not None
    return list(zones.iter("zone"))


def _of_type(path: Path, type_v2: str) -> etree._Element:
    return next(z for z in _zones(path) if z.get("type-v2") == type_v2)


def _build(run_tool: RunTool, path: Path) -> None:
    tree: dict[str, Any] = {
        "type": "vert",
        "children": [
            {"type": "worksheet", "name": "Sheet 1", "size": "300px"},
            {"type": "color-legend", "worksheet": "Sheet 1"},
            {"type": "blank"},
        ],
    }
    run_tool(
        tableau_build_layout_tree,
        BuildLayoutTreeInput,
        filepath=str(path),
        dashboard_name="Dash",
        layout_tree=tree,
    )


def test_the_layout_tree_writes_no_fixed_size_on_the_blank_or_the_legend(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)

    _build(run_tool, path)

    for type_v2 in ("empty", "color"):
        zone = _of_type(path, type_v2)
        assert zone.get("is-fixed") is None
        assert zone.get("fixed-size") is None


def test_removing_the_blank_lets_the_sheet_fill_the_column(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _build(run_tool, path)

    run_tool(
        tableau_modify_dashboard,
        ModifyDashboardInput,
        filepath=str(path),
        dashboard_name="Dash",
        remove_zone_id=str(_of_type(path, "empty").get("id")),
    )

    assert not any(z.get("type-v2") == "empty" for z in _zones(path))
    sheet = next(z for z in _zones(path) if _zone_kind(z) == "worksheet")
    assert sheet.get("is-fixed") is None
    assert sheet.get("fixed-size") is None
    assert _of_type(path, "color").get("name") == "Sheet 1"
