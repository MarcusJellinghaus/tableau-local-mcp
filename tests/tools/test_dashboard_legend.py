"""A sheet's colour, size or shape legend on a dashboard: placed freely, in a container
or in a layout tree.

The zone Tableau reads is ``<zone name=<sheet> type-v2=<type> pane-specification-id='0'
param=<the encoding's column>/>``; the schema accepts any such zone, so the attributes
are checked one by one.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp import state
from tableau_local_mcp.tools.dashboard_items import (
    AddDashboardItemInput,
    add_dashboard_item,
)
from tableau_local_mcp.tools.dashboard_layout import (
    ModifyDashboardLayoutInput,
    modify_dashboard_layout,
)
from tableau_local_mcp.tools.mark_properties import (
    AddMarkPropertyInput,
    ModifyLegendInput,
    add_mark_property,
    modify_legend,
)
from tableau_local_mcp.workbook_io import _check_path, _parse_workbook

RunTool = Callable[..., str]
SchemaErrors = Callable[[Path], list[str]]
WriteTwb = Callable[[str], Path]

_PARSER = etree.XMLParser(remove_blank_text=True)
_REGION = "[federated.sales].[none:Region:nk]"
_AMOUNT = "[federated.sales].[sum:Amount:qk]"
_COLOR = f"<color column='{_REGION}' />"
_SHEET = {"type": "worksheet", "worksheet_name": "Sheet 1"}


def _legend_node(mark_property: str, **more: str) -> dict[str, str]:
    node = {"type": "legend", "worksheet_name": "Sheet 1"}
    return {**node, "mark_property": mark_property, **more}


def _root(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


def _cached(path: Path) -> bytes:
    """Return the cached workbook's XML without the whitespace between elements."""
    return etree.tostring(etree.fromstring(etree.tostring(_root(path)), _PARSER))


def _legends(path: Path, legend_type: str = "color") -> list[etree._Element]:
    return list(
        _root(path).iterfind(
            f"./dashboards/dashboard[@name='Dash']/zones//zone[@type-v2='{legend_type}']"
        )
    )


def _add(run_tool: RunTool, path: Path, **fields: Any) -> str:
    return run_tool(
        add_dashboard_item,
        AddDashboardItemInput,
        file_path=str(path),
        dashboard_name="Dash",
        item_type="legend",
        **fields,
    )


def _encode(run_tool: RunTool, path: Path, encoding: str, field: str) -> None:
    run_tool(
        add_mark_property,
        AddMarkPropertyInput,
        file_path=str(path),
        worksheet_name="Sheet 1",
        mark_property=encoding,
        field_name=field,
    )


def _build(run_tool: RunTool, path: Path, tree: dict[str, Any]) -> str:
    return run_tool(
        modify_dashboard_layout,
        ModifyDashboardLayoutInput,
        file_path=str(path),
        dashboard_name="Dash",
        layout=tree,
    )


@pytest.mark.parametrize(
    ("legend_type", "encoding", "field", "param"),
    [
        ("color", None, None, _REGION),
        ("size", "size", "Amount", _AMOUNT),
        ("shape", "shape", "Region", _REGION),
    ],
)
def test_legend_at_a_position(
    write_twb: WriteTwb,
    run_tool: RunTool,
    schema_errors: SchemaErrors,
    legend_type: str,
    encoding: str | None,
    field: str | None,
    param: str,
) -> None:
    path = write_twb(BASE_TWB)
    if encoding is not None and field is not None:
        _encode(run_tool, path, encoding, field)

    reply = _add(
        run_tool,
        path,
        worksheet_name="Sheet 1",
        mark_property=legend_type,
        x=80000,
        y=10000,
    )

    [zone] = _legends(path, legend_type)
    assert reply.startswith(
        f"Added {legend_type} legend item {zone.get('id')} to 'Dash'."
    ), reply
    assert zone.get("name") == "Sheet 1"
    assert zone.get("pane-specification-id") == "0"
    assert zone.get("param") == param
    assert (zone.get("x"), zone.get("y")) == ("80000", "10000")
    assert (zone.get("w"), zone.get("h")) == ("20000", "50000")
    assert len(zone) == 0
    assert schema_errors(path) == []


def test_legend_in_a_column(
    write_twb: WriteTwb, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    path = write_twb(BASE_TWB)

    _add(
        run_tool,
        path,
        worksheet_name="Sheet 1",
        mark_property="color",
        container_id="3",
    )

    [zone] = _legends(path)
    column = zone.getparent()
    assert column is not None
    assert column.get("id") == "3"
    assert list(column.findall("zone"))[-1] is zone
    assert zone.get("param") == _REGION
    assert schema_errors(path) == []


def test_legend_on_top_of_the_layout_is_noted(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)

    reply = _add(run_tool, path, worksheet_name="Sheet 1", mark_property="color")

    [zone] = _legends(path)
    parent = zone.getparent()
    assert parent is not None
    assert parent.tag == "zones"
    assert f"Item {zone.get('id')} lies on top of the layout" in reply


def test_mark_property_in_upper_case_is_accepted(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)

    reply = _add(run_tool, path, worksheet_name="Sheet 1", mark_property="COLOR")

    [zone] = _legends(path)
    assert reply.startswith(f"Added color legend item {zone.get('id')} to 'Dash'.")


def test_unknown_mark_property_is_refused(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _parse_workbook(str(path))
    before = _cached(path)

    with pytest.raises(
        ToolFailure,
        match=r"^Invalid legend type 'colour'\. Use: color, size, shape$",
    ):
        _add(run_tool, path, worksheet_name="Sheet 1", mark_property="colour")
    assert _cached(path) == before


def test_sheet_without_that_encoding_is_refused(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _parse_workbook(str(path))
    before = _cached(path)

    with pytest.raises(
        ToolFailure, match=r"^Worksheet 'Sheet 1' has no field on size\. Add one"
    ):
        _add(run_tool, path, worksheet_name="Sheet 1", mark_property="size")
    assert _cached(path) == before


def test_unknown_sheet_is_refused(write_twb: WriteTwb, run_tool: RunTool) -> None:
    path = write_twb(BASE_TWB)

    with pytest.raises(
        ToolFailure, match=r"^Worksheet 'Nope' not found\. Available: Sheet 1, Sheet 2$"
    ):
        _add(run_tool, path, worksheet_name="Nope", mark_property="color")


_NEEDS_SHEET = r"^item_type 'legend' needs worksheet_name\.$"
_NO_FIELD = r"^item_type 'legend' takes no field_name; omit it\.$"


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        pytest.param(
            {
                "worksheet_name": "Sheet 1",
                "field_name": "Region",
                "mark_property": "color",
            },
            _NO_FIELD,
            id="field",
        ),
        pytest.param(
            {"parameter_name": "Threshold", "mark_property": "color"},
            _NEEDS_SHEET,
            id="parameter",
        ),
        pytest.param(
            {
                "parameter_name": "Threshold",
                "worksheet_name": "Sheet 1",
                "mark_property": "color",
            },
            r"^item_type 'legend' takes no parameter_name; omit it\.$",
            id="parameter_and_sheet",
        ),
        pytest.param({"mark_property": "color"}, _NEEDS_SHEET, id="without_sheet"),
        pytest.param(
            {"worksheet_name": "Sheet 1"},
            r"^item_type 'legend' needs mark_property\.$",
            id="without_mark_property",
        ),
        pytest.param(
            {"parameter_name": "Threshold", "mark_property": "colour"},
            _NEEDS_SHEET,
            id="parameter_with_unknown_type",
        ),
        pytest.param(
            {
                "worksheet_name": "Sheet 1",
                "field_name": "Region",
                "mark_property": "colour",
            },
            _NO_FIELD,
            id="field_with_unknown_type",
        ),
    ],
)
def test_wrong_combinations_are_refused(
    write_twb: WriteTwb, run_tool: RunTool, fields: dict[str, str], message: str
) -> None:
    path = write_twb(BASE_TWB)
    _parse_workbook(str(path))
    before = _cached(path)

    with pytest.raises(ToolFailure, match=message):
        _add(run_tool, path, **fields)
    assert _cached(path) == before


def test_sheet_coloured_by_measure_names(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(
        BASE_TWB.replace(
            _COLOR, "<color column='[federated.sales].[:Measure Names]' />"
        )
    )

    _add(run_tool, path, worksheet_name="Sheet 1", mark_property="color")

    [zone] = _legends(path)
    assert zone.get("param") == "[federated.sales].[:Measure Names]"


def test_the_first_pane_with_the_encoding_counts(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    panes = (
        "<panes>"
        "<pane><mark class='Automatic' /><encodings /></pane>"
        f"<pane><mark class='Automatic' /><encodings><color column='{_AMOUNT}' />"
        "</encodings></pane>"
    )
    path = write_twb(BASE_TWB.replace("<panes>", panes, 1))

    _add(run_tool, path, worksheet_name="Sheet 1", mark_property="color")

    [zone] = _legends(path)
    assert zone.get("param") == _AMOUNT


def test_sheet_not_on_the_dashboard_is_refused(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    run_tool(
        add_mark_property,
        AddMarkPropertyInput,
        file_path=str(path),
        worksheet_name="Sheet 2",
        mark_property="color",
        field_name="Amount",
    )
    before = _cached(path)

    with pytest.raises(
        ToolFailure,
        match=r"^Worksheet 'Sheet 2' isn't on 'Dash'; "
        r"place it on the dashboard first with add_dashboard_item\.$",
    ):
        _add(run_tool, path, worksheet_name="Sheet 2", mark_property="color")
    assert _legends(path) == []
    assert _cached(path) == before


def test_the_same_legend_twice_gives_two_zones(
    write_twb: WriteTwb, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    path = write_twb(BASE_TWB)

    _add(run_tool, path, worksheet_name="Sheet 1", mark_property="color")
    _add(run_tool, path, worksheet_name="Sheet 1", mark_property="color")

    first, second = _legends(path)
    assert first.get("param") == second.get("param") == _REGION
    assert first.get("id") != second.get("id")
    assert schema_errors(path) == []


def test_legend_node_in_a_column(
    write_twb: WriteTwb, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    path = write_twb(BASE_TWB)

    _build(
        run_tool,
        path,
        {
            "type": "vertical_container",
            "children": [_SHEET, _legend_node("color")],
        },
    )

    [zone] = _legends(path)
    assert zone.get("name") == "Sheet 1"
    assert zone.get("pane-specification-id") == "0"
    assert zone.get("param") == _REGION
    assert (zone.get("is-fixed"), zone.get("fixed-size")) == (None, None)
    assert schema_errors(path) == []


def test_legend_node_with_a_pixel_size_in_a_row(
    write_twb: WriteTwb, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    path = write_twb(BASE_TWB)
    _encode(run_tool, path, "size", "Amount")

    _build(
        run_tool,
        path,
        {
            "type": "horizontal_container",
            "children": [_SHEET, _legend_node("size", size="160px")],
        },
    )

    [zone] = _legends(path, "size")
    assert zone.get("param") == _AMOUNT
    assert (zone.get("is-fixed"), zone.get("fixed-size")) == ("true", "160")
    assert schema_errors(path) == []


@pytest.mark.parametrize(
    "node",
    [
        pytest.param({"type": "legend", "mark_property": "shape"}, id="no_sheet"),
        pytest.param({"type": "legend", "worksheet_name": "Sheet 1"}, id="no_mark"),
        pytest.param(
            {"type": "legend", "worksheet_name": "Sheet 1", "mark_property": 5},
            id="mark_number",
        ),
    ],
)
def test_legend_node_missing_an_input_is_refused(
    write_twb: WriteTwb, run_tool: RunTool, node: dict[str, Any]
) -> None:
    path = write_twb(BASE_TWB)
    _parse_workbook(str(path))
    before = _cached(path)

    with pytest.raises(
        ToolFailure,
        match=r"^A legend node needs 'worksheet_name' and 'mark_property'\.$",
    ):
        _build(
            run_tool,
            path,
            {"type": "vertical_container", "children": [_SHEET, node]},
        )
    assert _cached(path) == before


def test_legend_node_with_an_unknown_mark_property_is_refused(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)

    with pytest.raises(
        ToolFailure,
        match=r"^Invalid legend type 'colour'\. Use: color, size, shape$",
    ):
        _build(
            run_tool,
            path,
            {
                "type": "vertical_container",
                "children": [_SHEET, _legend_node("colour")],
            },
        )


def test_legend_node_of_a_sheet_without_the_encoding_is_refused(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)

    with pytest.raises(
        ToolFailure, match=r"^Worksheet 'Sheet 1' has no field on size\. Add one"
    ):
        _build(
            run_tool,
            path,
            {
                "type": "vertical_container",
                "children": [_SHEET, _legend_node("size")],
            },
        )


@pytest.mark.parametrize(
    ("legend_type", "message"),
    [
        ("colour", r"^Invalid legend type 'colour'\. Use: color, size, shape$"),
        ("size", r"^Worksheet 'Sheet 1' has no field on size\. Add one"),
    ],
)
def test_modify_legend_keeps_its_refusals(
    write_twb: WriteTwb, run_tool: RunTool, legend_type: str, message: str
) -> None:
    path = write_twb(BASE_TWB)

    with pytest.raises(ToolFailure, match=message):
        run_tool(
            modify_legend,
            ModifyLegendInput,
            file_path=str(path),
            worksheet_name="Sheet 1",
            mark_property=legend_type,
        )
