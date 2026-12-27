"""The tools on the unmodified 18.1 sample write the forms its manifest declares."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from check_samples import Damage, write_undeclared_sample
from lxml import etree
from pydantic import BaseModel

from tableau_local_mcp import state
from tableau_local_mcp.checks.read import read_package
from tableau_local_mcp.checks.run import check_root
from tableau_local_mcp.tools.dashboards import (
    CreateDashboardInput,
    tableau_create_dashboard,
)
from tableau_local_mcp.tools.filters_worksheet import (
    AddRelativeDateFilterInput,
    tableau_add_relative_date_filter,
)
from tableau_local_mcp.tools.worksheets_combo import (
    CreateComboChartInput,
    tableau_create_combo_chart,
)
from tableau_local_mcp.tools.worksheets_create import (
    CreateWorksheetInput,
    DuplicateWorksheetInput,
    tableau_create_worksheet,
    tableau_duplicate_worksheet,
)
from tableau_local_mcp.tools.worksheets_modify import (
    ModifyWorksheetInput,
    SetMarkTypeInput,
    tableau_modify_worksheet,
    tableau_set_mark_type,
)
from tableau_local_mcp.workbook_io import _check_path

Run = Callable[..., str]
MANIFEST = "<document-format-change-manifest>"


def _cached(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


def _add_date_filter(run_tool: Run, path: Path) -> etree._Element:
    """Add a relative date filter on Order Date to Sheet 1; return the filter."""
    run_tool(
        tableau_add_relative_date_filter,
        AddRelativeDateFilterInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        field_name="Order Date",
        period_type="months",
        range_type="current",
    )
    filt = _cached(path).find(
        "worksheets/worksheet[@name='Sheet 1']/table/view/filter[@class='relative-date']"
    )
    assert filt is not None
    return filt


def test_date_filter_without_entry_writes_period_type(
    damage: Damage, run_tool: Run
) -> None:
    path = damage()
    filt = _add_date_filter(run_tool, path)

    assert filt.get("period-type") == "month"
    assert filt.get("period-type-v2") is None
    kinds = {f.kind for f in check_root(_cached(path))}
    assert not kinds & {"schema", "date-filter"}


@pytest.mark.parametrize("entry", ["ISO8601PeriodTypes", "ManifestByVersion"])
def test_date_filter_with_entry_writes_period_type_v2(
    damage: Damage, run_tool: Run, entry: str
) -> None:
    path = damage((MANIFEST, f"{MANIFEST}<{entry} />"))
    filt = _add_date_filter(run_tool, path)

    assert filt.get("period-type-v2") == "month"
    assert filt.get("period-type") is None


# (window class, sheet name) of what _create_sheets writes
_NEW_SHEETS = [
    ("worksheet", "New"),
    ("worksheet", "Copy"),
    ("worksheet", "Combo"),
    ("dashboard", "Dash"),
]


def _create_sheets(run_tool: Run, path: Path) -> etree._Element:
    """Create, duplicate and combo a worksheet, then a dashboard; return the tree."""
    filepath = str(path)
    run_tool(
        tableau_create_worksheet,
        CreateWorksheetInput,
        filepath=filepath,
        worksheet_name="New",
        rows=["Product"],
    )
    run_tool(
        tableau_duplicate_worksheet,
        DuplicateWorksheetInput,
        filepath=filepath,
        source_worksheet="Sheet 1",
        new_name="Copy",
    )
    run_tool(
        tableau_create_combo_chart,
        CreateComboChartInput,
        filepath=filepath,
        worksheet_name="Combo",
        dimensions=["Order Date"],
        measure_1="Amount",
        measure_2="avg:Amount:qk",
    )
    run_tool(
        tableau_create_dashboard,
        CreateDashboardInput,
        filepath=filepath,
        dashboard_name="Dash",
        worksheets=[{"worksheet_name": "Sheet 1"}],
    )
    return _cached(path)


def _sheet_and_window(
    root: etree._Element, kind: str, name: str
) -> tuple[etree._Element, etree._Element]:
    sheet = next(s for s in root.iter(kind) if s.get("name") == name)
    window = next(
        w
        for w in root.findall("windows/window")
        if w.get("class") == kind and w.get("name") == name
    )
    return sheet, window


def test_undeclared_ids_are_not_written(tmp_path: Path, run_tool: Run) -> None:
    path = write_undeclared_sample(tmp_path / "undeclared.twbx")
    root = _create_sheets(run_tool, path)

    for kind, name in _NEW_SHEETS:
        _sheet_and_window(root, kind, name)  # both exist
    assert root.find(".//simple-id") is None
    kinds = {f.kind for f in check_root(root)}
    assert not kinds & {"schema", "simple-id"}


def test_declared_ids_are_written(damage: Damage, run_tool: Run) -> None:
    root = _create_sheets(run_tool, damage())

    for kind, name in _NEW_SHEETS:
        for element in _sheet_and_window(root, kind, name):
            assert element[-1].tag == "simple-id", (kind, name, element.tag)
    kinds = {f.kind for f in check_root(root)}
    assert not kinds & {"schema", "simple-id"}


def _manifest_tags(root: etree._Element) -> list[str]:
    manifest = root.find("document-format-change-manifest")
    assert manifest is not None
    return [str(child.tag) for child in manifest]


# (tool, input model, fields) that each write a Density mark on the sample
_DENSITY_CALLS: list[tuple[Callable[..., Any], type[BaseModel], dict[str, Any]]] = [
    (
        tableau_set_mark_type,
        SetMarkTypeInput,
        {"worksheet_name": "Sheet 1", "mark_type": "Density"},
    ),
    (
        tableau_modify_worksheet,
        ModifyWorksheetInput,
        {"worksheet_name": "Sheet 1", "mark_type": "Density"},
    ),
    (
        tableau_create_worksheet,
        CreateWorksheetInput,
        {"worksheet_name": "New", "rows": ["Product"], "mark_type": "Density"},
    ),
    (
        tableau_create_combo_chart,
        CreateComboChartInput,
        {
            "worksheet_name": "Combo",
            "dimensions": ["Order Date"],
            "measure_1": "Amount",
            "measure_2": "avg:Amount:qk",
            "measure_2_mark": "Density",
        },
    ),
]


@pytest.mark.parametrize(
    ("tool", "model", "fields"),
    _DENSITY_CALLS,
    ids=[call[0].__name__ for call in _DENSITY_CALLS],
)
def test_density_declares_heatmap(
    damage: Damage,
    run_tool: Run,
    tool: Callable[..., Any],
    model: type[BaseModel],
    fields: dict[str, Any],
) -> None:
    path = damage()
    before = read_package(path)[0]
    assert before is not None
    assert "Heatmap" not in _manifest_tags(before)
    run_tool(tool, model, filepath=str(path), **fields)

    root = _cached(path)
    assert _manifest_tags(root).count("Heatmap") == 1
    kinds = {f.kind for f in check_root(root)}
    assert not kinds & {"schema", "heatmap"}


def test_measure_filter_text_declares_no_heatmap(damage: Damage, run_tool: Run) -> None:
    path = damage()
    run_tool(
        tableau_create_worksheet,
        CreateWorksheetInput,
        filepath=str(path),
        worksheet_name="Grid",
        mark_type="Density",
        measure_filter=["Amount"],
    )
    root = _cached(path)
    assert "Heatmap" not in _manifest_tags(root)
    assert root.find(".//mark[@class='Heatmap']") is None
