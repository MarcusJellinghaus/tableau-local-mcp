"""The checker reads the field of a legend zone as it does for a filter card."""

from collections.abc import Callable
from pathlib import Path

import pytest
from lxml import etree
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp import state
from tableau_local_mcp.checks.findings import Finding
from tableau_local_mcp.checks.run import check_root
from tableau_local_mcp.tools.dashboard_items import (
    AddDashboardItemInput,
    tableau_add_dashboard_item,
)
from tableau_local_mcp.workbook_io import _check_path

RunTool = Callable[..., str]
WriteTwb = Callable[[str], Path]

_SHEET_ZONE = "<zone h='94000' id='5' name='Sheet 1' w='100000' x='0' y='6000' />"


def _legend(kind: str, param: str) -> str:
    return (
        f"<zone h='10000' id='6' name='Sheet 1' pane-specification-id='0' "
        f"param='{param}' type-v2='{kind}' w='20000' x='80000' y='0' />"
    )


def _zone_findings(root: etree._Element) -> list[Finding]:
    return [f for f in check_root(root) if f.kind == "zone"]


def _with_legend(kind: str, param: str) -> etree._Element:
    text = BASE_TWB.replace(_SHEET_ZONE, _SHEET_ZONE + _legend(kind, param), 1)
    return etree.fromstring(text.encode("utf-8"))


@pytest.mark.parametrize("kind", ["color", "size", "shape"])
def test_legend_of_an_undeclared_field_is_a_zone_problem(kind: str) -> None:
    found = _zone_findings(_with_legend(kind, "[federated.sales].[none:Gone:nk]"))
    assert [(f.severity, f.owner) for f in found] == [("problem", "dashboard 'Dash'")]
    assert found[0].message.startswith(f"zone 6 ({kind}): "), found[0].message


def test_legend_placed_by_the_tool_gives_no_finding(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    run_tool(
        tableau_add_dashboard_item,
        AddDashboardItemInput,
        filepath=str(path),
        dashboard_name="Dash",
        item_type="legend",
        worksheet_name="Sheet 1",
        mark_property="color",
        container_id="3",
    )
    root = state.context.workbooks[_check_path(str(path))].getroot()
    assert root.find(".//zone[@type-v2='color']") is not None
    assert _zone_findings(root) == []


def test_measure_names_legend_gives_no_finding() -> None:
    measure_names = "[federated.sales].[:Measure Names]"
    root = _with_legend("color", measure_names)
    sheet_color = root.find(".//worksheet[@name='Sheet 1']//encodings/color")
    assert sheet_color is not None
    sheet_color.set("column", measure_names)
    assert _zone_findings(root) == []
