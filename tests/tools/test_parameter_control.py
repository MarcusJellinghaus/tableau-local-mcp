"""tableau_add_dashboard_item, item_type 'parameter': a parameter control on a dashboard."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp import state
from tableau_local_mcp.checks.findings import problems
from tableau_local_mcp.checks.run import check_root
from tableau_local_mcp.tools.dashboard_items import (
    AddDashboardItemInput,
    tableau_add_dashboard_item,
)
from tableau_local_mcp.tools.dashboards import (
    CreateDashboardInput,
    tableau_create_dashboard,
)
from tableau_local_mcp.tools.parameters import AddParameterInput, tableau_add_parameter
from tableau_local_mcp.tools.worksheets_create import (
    CreateWorksheetInput,
    tableau_create_worksheet,
)
from tableau_local_mcp.workbook_io import _check_path, _parse_workbook

RunTool = Callable[..., str]
SchemaErrors = Callable[[Path], list[str]]
WriteTwb = Callable[[str], Path]

_PARSER = etree.XMLParser(remove_blank_text=True)
_THRESHOLD = "[Parameters].[Parameter 1]"


def _root(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


def _cached(path: Path) -> bytes:
    """Return the cached workbook's XML without the whitespace between elements."""
    return etree.tostring(etree.fromstring(etree.tostring(_root(path)), _PARSER))


def _controls(path: Path, dashboard: str) -> list[etree._Element]:
    return list(
        _root(path).iterfind(
            f"./dashboards/dashboard[@name='{dashboard}']/zones//zone[@type-v2='paramctrl']"
        )
    )


def _column(path: Path) -> etree._Element:
    column = _root(path).find("./dashboards/dashboard[@name='C']/zones/zone/zone")
    assert column is not None
    assert column.get("param") == "vert"
    return column


def _add(run_tool: RunTool, path: Path, dashboard: str, **fields: Any) -> str:
    return run_tool(
        tableau_add_dashboard_item,
        AddDashboardItemInput,
        filepath=str(path),
        dashboard_name=dashboard,
        item_type="parameter",
        **fields,
    )


def _clean(path: Path, schema_errors: SchemaErrors) -> None:
    assert schema_errors(path) == []
    assert problems(check_root(_root(path))) == []


def test_parameter_name_alone_adds_a_minimal_control(
    write_twb: WriteTwb, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    path = write_twb(BASE_TWB)

    reply = _add(run_tool, path, "Dash", parameter_name="threshold")

    [zone] = _controls(path, "Dash")
    assert reply.startswith(f"Added parameter control item {zone.get('id')} to 'Dash'.")
    assert sorted(zone.attrib) == ["h", "id", "param", "type-v2", "w", "x", "y"]
    assert zone.get("param") == _THRESHOLD
    assert len(zone) == 0
    _clean(path, schema_errors)


_NEEDS = r"^item_type 'parameter' needs parameter_name\.$"


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        pytest.param(
            {"parameter_name": "Threshold", "worksheet_name": "Sheet 1"},
            r"^item_type 'parameter' takes no worksheet_name; omit it\.$",
            id="sheet",
        ),
        pytest.param(
            {
                "parameter_name": "Threshold",
                "field_name": "Region",
                "worksheet_name": "Sheet 1",
            },
            r"^item_type 'parameter' takes no field_name and worksheet_name;"
            r" omit them\.$",
            id="field_and_sheet",
        ),
        pytest.param({"worksheet_name": "Sheet 1"}, _NEEDS, id="sheet_alone"),
        pytest.param({}, _NEEDS, id="nothing"),
    ],
)
def test_parameter_name_alone(
    write_twb: WriteTwb, run_tool: RunTool, fields: dict[str, str], message: str
) -> None:
    path = write_twb(BASE_TWB)
    _parse_workbook(str(path))
    before = _cached(path)

    with pytest.raises(ToolFailure, match=message):
        _add(run_tool, path, "Dash", **fields)
    assert _cached(path) == before


def test_unknown_parameter_is_refused(write_twb: WriteTwb, run_tool: RunTool) -> None:
    path = write_twb(BASE_TWB)
    _parse_workbook(str(path))
    before = _cached(path)

    with pytest.raises(ToolFailure, match=r"Parameter 'Nope' not found\. Available: "):
        _add(run_tool, path, "Dash", parameter_name="Nope")
    assert _cached(path) == before


def test_the_same_control_twice_gives_two_zones(
    write_twb: WriteTwb, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    path = write_twb(BASE_TWB)

    _add(run_tool, path, "Dash", parameter_name="Threshold")
    _add(run_tool, path, "Dash", parameter_name="Threshold")

    zones = _controls(path, "Dash")
    assert [z.get("param") for z in zones] == [_THRESHOLD, _THRESHOLD]
    assert zones[0].get("id") != zones[1].get("id")
    _clean(path, schema_errors)


def test_control_in_a_column_keeps_its_own_height(
    sheet_workbook: Callable[..., Path], run_tool: RunTool, schema_errors: SchemaErrors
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
    run_tool(
        tableau_add_parameter,
        AddParameterInput,
        filepath=str(path),
        param_name="Threshold",
        datatype="integer",
        current_value="5",
    )
    _add(
        run_tool,
        path,
        "C",
        parameter_name="Threshold",
        container_id=_column(path).get("id"),
    )

    one, two, control = _column(path).findall("zone")
    assert [one.get("name"), two.get("name"), control.get("type-v2")] == [
        "Sheet 1",
        "Sheet 2",
        "paramctrl",
    ]
    assert (control.get("is-fixed"), control.get("fixed-size")) == (None, None)
    assert one.get("is-fixed") == "true"
    assert two.get("is-fixed") is None
    _clean(path, schema_errors)
