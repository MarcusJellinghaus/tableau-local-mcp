"""Legends and parameter controls without a size keep their own height in a column."""

from collections.abc import Callable
from pathlib import Path

import pytest
from lxml import etree

from tableau_local_mcp import state
from tableau_local_mcp.checks.findings import problems
from tableau_local_mcp.checks.run import check_root
from tableau_local_mcp.tools.dashboard_items import (
    ModifyDashboardItemInput,
    tableau_modify_dashboard_item,
)
from tableau_local_mcp.tools.dashboards import (
    CreateDashboardInput,
    tableau_create_dashboard,
)
from tableau_local_mcp.tools.encodings import AddEncodingInput, tableau_add_encoding
from tableau_local_mcp.tools.parameters import AddParameterInput, tableau_add_parameter
from tableau_local_mcp.tools.worksheets_create import (
    CreateWorksheetInput,
    tableau_create_worksheet,
)
from tableau_local_mcp.workbook_io import _check_path

RunTool = Callable[..., str]
SchemaErrors = Callable[[Path], list[str]]


def _root(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


def _column(path: Path) -> etree._Element:
    column = _root(path).find("./dashboards/dashboard[@name='C']/zones/zone/zone")
    assert column is not None
    assert column.get("param") == "vert"
    return column


def _sizing(zone: etree._Element) -> tuple[str | None, str | None]:
    return zone.get("is-fixed"), zone.get("fixed-size")


def _legend(path: Path, run_tool: RunTool, kind: str) -> dict[str, str]:
    run_tool(
        tableau_add_encoding,
        AddEncodingInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        encoding_type=kind,
        field_name="Region",
    )
    encoding = _root(path).find(f".//worksheet[@name='Sheet 1']//encodings/{kind}")
    assert encoding is not None
    return {"name": "Sheet 1", "param": encoding.get("column", ""), "type-v2": kind}


def _control(path: Path, run_tool: RunTool, kind: str) -> dict[str, str]:
    run_tool(
        tableau_add_parameter,
        AddParameterInput,
        filepath=str(path),
        param_name="Threshold",
        datatype="integer",
        current_value="5",
    )
    column = _root(path).find(
        ".//datasource[@name='Parameters']/column[@caption='Threshold']"
    )
    assert column is not None
    return {"param": f"[Parameters].{column.get('name')}", "type-v2": kind}


@pytest.mark.parametrize(
    ("kind", "attrs"),
    [
        ("color", _legend),
        ("size", _legend),
        ("shape", _legend),
        ("paramctrl", _control),
    ],
)
def test_zone_without_a_size_keeps_its_height_and_the_last_sheet_fills_the_rest(
    sheet_workbook: Callable[..., Path],
    run_tool: RunTool,
    schema_errors: SchemaErrors,
    kind: str,
    attrs: Callable[[Path, RunTool, str], dict[str, str]],
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    run_tool(
        tableau_create_worksheet,
        CreateWorksheetInput,
        filepath=str(path),
        worksheet_name="Sheet 2",
        rows=["Amount"],
        cols=["Region"],
    )
    run_tool(
        tableau_create_dashboard,
        CreateDashboardInput,
        filepath=str(path),
        dashboard_name="C",
        worksheets=[{"worksheet_name": "Sheet 1"}, {"worksheet_name": "Sheet 2"}],
        layout="vertical",
        show_title=False,
    )
    extra = attrs(path, run_tool, kind)
    first = _column(path).find("zone")
    assert first is not None
    first.addnext(
        etree.Element(
            "zone",
            {"h": "10000", "id": "90", "w": "100000", "x": "0", "y": "50000", **extra},
        )
    )
    run_tool(
        tableau_modify_dashboard_item,
        ModifyDashboardItemInput,
        filepath=str(path),
        dashboard_name="C",
        item_name="Sheet 1",
        h=30000,
    )
    column = _column(path)
    one, zone, two = column.findall("zone")
    assert [one.get("name"), zone.get("id"), two.get("name")] == [
        "Sheet 1",
        "90",
        "Sheet 2",
    ]
    assert _sizing(one) == ("true", "270")
    assert _sizing(zone) == (None, None)
    assert _sizing(two) == (None, None)
    assert column.get("layout-strategy-id") is None
    assert schema_errors(path) == []
    assert problems(check_root(_root(path))) == []
