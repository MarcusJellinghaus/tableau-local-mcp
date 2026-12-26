"""Tests for ``tableau_add_dashboard_filter`` from ``tools/dashboard_layout.py``.

Dashboard quick filters reference the exact column of the worksheet's filter. These
tests are split out of ``test_dashboard_layout.py`` to keep it under the 600-line
file-size limit.
"""

from collections.abc import Callable
from pathlib import Path

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp import state
from tableau_local_mcp.tools.dashboard_layout import (
    AddDashboardFilterInput,
    tableau_add_dashboard_filter,
)
from tableau_local_mcp.tools.filters_worksheet import (
    AddWorksheetFilterInput,
    tableau_add_worksheet_filter,
)
from tableau_local_mcp.workbook_io import _check_path

CATEGORICAL_ALL = {"filter_type": "categorical", "mode": "all"}
QUANTITATIVE_MIN = {"filter_type": "quantitative", "mode": "min", "min_value": "0"}


def _add_ws_filter(
    path: Path, run_tool: Callable[..., str], field: str, filter_fields: dict[str, str]
) -> str:
    """Add a worksheet filter on ``field`` to Sheet 1 and return its ``column``."""
    reply = run_tool(
        tableau_add_worksheet_filter,
        AddWorksheetFilterInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        field_name=field,
        **filter_fields,
    )
    assert reply.startswith("✅"), reply
    root = state.context.workbooks[_check_path(str(path))].getroot()
    filters = root.findall("./worksheets/worksheet/table/view/filter")
    assert filters, reply
    return str(filters[-1].get("column"))


def _add_db_filter(path: Path, run_tool: Callable[..., str], field: str) -> str:
    return run_tool(
        tableau_add_dashboard_filter,
        AddDashboardFilterInput,
        filepath=str(path),
        dashboard_name="D",
        worksheet_name="Sheet 1",
        field_name=field,
    )


def _new_zone(path: Path, reply: str) -> etree._Element:
    zone_id = reply.split("**Zone ID:** ")[1].split("\n")[0]
    root = state.context.workbooks[_check_path(str(path))].getroot()
    zones = root.find("./dashboards/dashboard/zones")
    assert zones is not None
    return next(z for z in zones.iter("zone") if z.get("id") == zone_id)


def _add_ds_column(path: Path, column_xml: str) -> None:
    ds = (
        state.context.workbooks[_check_path(str(path))]
        .getroot()
        .find("./datasources/datasource")
    )
    assert ds is not None
    ds.findall("column")[-1].addnext(etree.fromstring(column_xml))


@pytest.mark.parametrize(
    ("field", "filter_fields", "suffix"),
    [
        ("Region", CATEGORICAL_ALL, "[none:Region:nk]"),
        ("Amount", QUANTITATIVE_MIN, "[sum:Amount:qk]"),
    ],
    ids=["dimension", "measure"],
)
def test_dashboard_filter_param_is_worksheet_filter_column(
    dashboard_workbook: Path,
    run_tool: Callable[..., str],
    schema_errors: Callable[[Path], list[str]],
    field: str,
    filter_fields: dict[str, str],
    suffix: str,
) -> None:
    column = _add_ws_filter(dashboard_workbook, run_tool, field, filter_fields)
    reply = _add_db_filter(dashboard_workbook, run_tool, field)
    assert reply.startswith("✅"), reply
    zone = _new_zone(dashboard_workbook, reply)
    assert zone.get("name") == "Sheet 1"
    assert zone.get("type-v2") == "filter"
    assert zone.get("param") == column
    assert column.endswith(suffix)
    assert schema_errors(dashboard_workbook) == []


@pytest.mark.parametrize(
    ("column_xml", "field", "filter_fields", "prefix", "suffix"),
    [
        (
            "<column caption='Size' datatype='string' name='[Size]'"
            " role='dimension' type='ordinal' />",
            "Size",
            CATEGORICAL_ALL,
            "[none:",
            ":ok]",
        ),
        (
            "<column caption='Ratio' datatype='real' name='[Calculation_1]'"
            " role='measure' type='quantitative'>"
            "<calculation class='tableau' formula='[Amount] / 2' /></column>",
            "Ratio",
            QUANTITATIVE_MIN,
            "[usr:",
            ":qk]",
        ),
    ],
    ids=["ordinal_dimension", "calculated_measure"],
)
def test_dashboard_filter_param_keeps_derivation_and_type(
    dashboard_workbook: Path,
    run_tool: Callable[..., str],
    column_xml: str,
    field: str,
    filter_fields: dict[str, str],
    prefix: str,
    suffix: str,
) -> None:
    _add_ds_column(dashboard_workbook, column_xml)
    column = _add_ws_filter(dashboard_workbook, run_tool, field, filter_fields)
    reply = _add_db_filter(dashboard_workbook, run_tool, field)
    assert reply.startswith("✅"), reply
    param = _new_zone(dashboard_workbook, reply).get("param")
    assert param == column
    assert param is not None
    assert prefix in param
    assert param.endswith(suffix)


def test_dashboard_filter_without_worksheet_filter_is_an_error(
    dashboard_workbook: Path, run_tool: Callable[..., str]
) -> None:
    before = etree.tostring(
        state.context.workbooks[_check_path(str(dashboard_workbook))]
    )
    with pytest.raises(ToolFailure, match="tableau_add_worksheet_filter"):
        _add_db_filter(dashboard_workbook, run_tool, "Region")
    assert (
        etree.tostring(state.context.workbooks[_check_path(str(dashboard_workbook))])
        == before
    )


def test_dashboard_filter_matches_multi_prefix_column(
    dashboard_workbook: Path, run_tool: Callable[..., str]
) -> None:
    root = state.context.workbooks[_check_path(str(dashboard_workbook))].getroot()
    ds = root.find("./datasources/datasource")
    view = root.find("./worksheets/worksheet/table/view")
    assert ds is not None
    assert view is not None
    column = f"[{ds.get('name')}].[pcto:sum:Amount:qk]"
    etree.SubElement(view, "filter", {"class": "quantitative", "column": column})
    reply = _add_db_filter(dashboard_workbook, run_tool, "amount")
    assert reply.startswith("✅"), reply
    assert _new_zone(dashboard_workbook, reply).get("param") == column
