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
from tableau_local_mcp.tools.dashboard_objects import (
    AddDashboardFilterInput,
    tableau_add_dashboard_filter,
)
from tableau_local_mcp.tools.dashboard_tree import (
    BuildLayoutTreeInput,
    tableau_build_layout_tree,
)
from tableau_local_mcp.tools.encodings import (
    AddEncodingInput,
    SetLegendInput,
    tableau_add_encoding,
    tableau_set_legend,
)
from tableau_local_mcp.workbook_io import _check_path, _parse_workbook

RunTool = Callable[..., str]
SchemaErrors = Callable[[Path], list[str]]
WriteTwb = Callable[[str], Path]

_PARSER = etree.XMLParser(remove_blank_text=True)
_REGION = "[federated.sales].[none:Region:nk]"
_AMOUNT = "[federated.sales].[sum:Amount:qk]"
_COLOR = f"<color column='{_REGION}' />"
_COMBINATION = (
    r"^Give parameter_name alone, or worksheet_name with field_name"
    r" or with legend_type\.$"
)
_SHEET = {"type": "worksheet", "name": "Sheet 1"}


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
        tableau_add_dashboard_filter,
        AddDashboardFilterInput,
        filepath=str(path),
        dashboard_name="Dash",
        **fields,
    )


def _encode(run_tool: RunTool, path: Path, encoding: str, field: str) -> None:
    run_tool(
        tableau_add_encoding,
        AddEncodingInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        encoding_type=encoding,
        field_name=field,
    )


def _build(run_tool: RunTool, path: Path, tree: dict[str, Any]) -> str:
    return run_tool(
        tableau_build_layout_tree,
        BuildLayoutTreeInput,
        filepath=str(path),
        dashboard_name="Dash",
        layout_tree=tree,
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
        legend_type=legend_type,
        x=80000,
        y=10000,
    )

    [zone] = _legends(path, legend_type)
    assert reply.startswith(
        f"Added {legend_type} legend zone {zone.get('id')} to 'Dash'."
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
        legend_type="color",
        parent_zone_id="3",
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

    reply = _add(run_tool, path, worksheet_name="Sheet 1", legend_type="color")

    [zone] = _legends(path)
    parent = zone.getparent()
    assert parent is not None
    assert parent.tag == "zones"
    assert f"Zone {zone.get('id')} lies on top of the layout" in reply


def test_legend_type_in_upper_case_is_accepted(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)

    reply = _add(run_tool, path, worksheet_name="Sheet 1", legend_type="COLOR")

    [zone] = _legends(path)
    assert reply.startswith(f"Added color legend zone {zone.get('id')} to 'Dash'.")


def test_unknown_legend_type_is_refused(write_twb: WriteTwb, run_tool: RunTool) -> None:
    path = write_twb(BASE_TWB)
    _parse_workbook(str(path))
    before = _cached(path)

    with pytest.raises(
        ToolFailure,
        match=r"^Invalid legend type 'colour'\. Use: color, size, shape$",
    ):
        _add(run_tool, path, worksheet_name="Sheet 1", legend_type="colour")
    assert _cached(path) == before


def test_sheet_without_that_encoding_is_refused(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _parse_workbook(str(path))
    before = _cached(path)

    with pytest.raises(
        ToolFailure, match=r"^Worksheet 'Sheet 1' has no size encoding\.$"
    ):
        _add(run_tool, path, worksheet_name="Sheet 1", legend_type="size")
    assert _cached(path) == before


def test_unknown_sheet_is_refused(write_twb: WriteTwb, run_tool: RunTool) -> None:
    path = write_twb(BASE_TWB)

    with pytest.raises(ToolFailure, match=r"^Worksheet 'Nope' not found\.$"):
        _add(run_tool, path, worksheet_name="Nope", legend_type="color")


@pytest.mark.parametrize(
    "fields",
    [
        pytest.param(
            {
                "worksheet_name": "Sheet 1",
                "field_name": "Region",
                "legend_type": "color",
            },
            id="field",
        ),
        pytest.param(
            {"parameter_name": "Threshold", "legend_type": "color"}, id="parameter"
        ),
        pytest.param(
            {
                "parameter_name": "Threshold",
                "worksheet_name": "Sheet 1",
                "legend_type": "color",
            },
            id="parameter_and_sheet",
        ),
        pytest.param({"legend_type": "color"}, id="without_sheet"),
        pytest.param(
            {"parameter_name": "Threshold", "legend_type": "colour"},
            id="parameter_with_unknown_type",
        ),
        pytest.param(
            {
                "worksheet_name": "Sheet 1",
                "field_name": "Region",
                "legend_type": "colour",
            },
            id="field_with_unknown_type",
        ),
    ],
)
def test_wrong_combinations_are_refused(
    write_twb: WriteTwb, run_tool: RunTool, fields: dict[str, str]
) -> None:
    path = write_twb(BASE_TWB)
    _parse_workbook(str(path))
    before = _cached(path)

    with pytest.raises(ToolFailure, match=_COMBINATION):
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

    _add(run_tool, path, worksheet_name="Sheet 1", legend_type="color")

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

    _add(run_tool, path, worksheet_name="Sheet 1", legend_type="color")

    [zone] = _legends(path)
    assert zone.get("param") == _AMOUNT


def test_sheet_not_on_the_dashboard_is_refused(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    run_tool(
        tableau_add_encoding,
        AddEncodingInput,
        filepath=str(path),
        worksheet_name="Sheet 2",
        encoding_type="color",
        field_name="Amount",
    )
    before = _cached(path)

    with pytest.raises(
        ToolFailure,
        match=r"^Worksheet 'Sheet 2' isn't on 'Dash'; place it on the dashboard first\.$",
    ):
        _add(run_tool, path, worksheet_name="Sheet 2", legend_type="color")
    assert _legends(path) == []
    assert _cached(path) == before


def test_the_same_legend_twice_gives_two_zones(
    write_twb: WriteTwb, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    path = write_twb(BASE_TWB)

    _add(run_tool, path, worksheet_name="Sheet 1", legend_type="color")
    _add(run_tool, path, worksheet_name="Sheet 1", legend_type="color")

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
            "type": "vert",
            "children": [_SHEET, {"type": "color-legend", "worksheet": "Sheet 1"}],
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
            "type": "horz",
            "children": [
                _SHEET,
                {"type": "size-legend", "worksheet": "Sheet 1", "size": "160px"},
            ],
        },
    )

    [zone] = _legends(path, "size")
    assert zone.get("param") == _AMOUNT
    assert (zone.get("is-fixed"), zone.get("fixed-size")) == ("true", "160")
    assert schema_errors(path) == []


def test_legend_node_without_a_worksheet_is_refused(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _parse_workbook(str(path))
    before = _cached(path)

    with pytest.raises(ToolFailure, match=r"^Worksheet 'None' not found\.$"):
        _build(
            run_tool,
            path,
            {"type": "vert", "children": [_SHEET, {"type": "shape-legend"}]},
        )
    assert _cached(path) == before


def test_legend_node_of_a_sheet_without_the_encoding_is_refused(
    write_twb: WriteTwb, run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)

    with pytest.raises(
        ToolFailure, match=r"^Worksheet 'Sheet 1' has no size encoding\.$"
    ):
        _build(
            run_tool,
            path,
            {
                "type": "vert",
                "children": [_SHEET, {"type": "size-legend", "worksheet": "Sheet 1"}],
            },
        )


@pytest.mark.parametrize(
    ("legend_type", "message"),
    [
        ("colour", r"^Invalid legend type 'colour'\. Use: color, size, shape$"),
        ("size", r"^Worksheet 'Sheet 1' has no size encoding\.$"),
    ],
)
def test_set_legend_keeps_its_refusals(
    write_twb: WriteTwb, run_tool: RunTool, legend_type: str, message: str
) -> None:
    path = write_twb(BASE_TWB)

    with pytest.raises(ToolFailure, match=message):
        run_tool(
            tableau_set_legend,
            SetLegendInput,
            filepath=str(path),
            worksheet_name="Sheet 1",
            legend_type=legend_type,
        )
