"""tableau_describe_workbook with a name: the settings of a worksheet."""

from collections.abc import Callable
from pathlib import Path

import pytest
from lxml import etree

from tableau_local_mcp import state
from tableau_local_mcp.reply_stop import LINE_CHARS
from tableau_local_mcp.tools.annotations import (
    AddReferenceLineInput,
    tableau_add_reference_line,
)
from tableau_local_mcp.tools.calc_fields import (
    AddCalculatedFieldInput,
    tableau_add_calculated_field,
)
from tableau_local_mcp.tools.describe_workbook import (
    DescribeWorkbookInput,
    tableau_describe_workbook,
)
from tableau_local_mcp.tools.encodings import (
    AddEncodingInput,
    SetLegendInput,
    tableau_add_encoding,
    tableau_set_legend,
)
from tableau_local_mcp.tools.formatting import SetAxisInput, tableau_set_axis
from tableau_local_mcp.tools.sorts import AddSortInput, tableau_add_sort
from tableau_local_mcp.tools.worksheets_create import (
    CreateWorksheetInput,
    tableau_create_worksheet,
)
from tableau_local_mcp.workbook_io import _check_path

_REGIONS = ["West", "East", "North", "South"]


def _lines(
    run_tool: Callable[..., str], path: Path, sheet: str = "Sheet 1"
) -> list[str]:
    reply = run_tool(
        tableau_describe_workbook,
        DescribeWorkbookInput,
        filepath=str(path),
        name=sheet,
    )
    return reply.split("\n")


def _sort(run_tool: Callable[..., str], path: Path, **fields: object) -> None:
    reply = run_tool(
        tableau_add_sort,
        AddSortInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        field_name="Region",
        **fields,
    )
    assert reply.startswith("Added"), reply


def test_manual_sort_shows_its_order_without_direction(
    sheet_workbook: Callable[..., Path], run_tool: Callable[..., str]
) -> None:
    path = sheet_workbook(["Region"], ["Amount"])
    _sort(run_tool, path, sort_type="manual", manual_order=_REGIONS)

    lines = _lines(run_tool, path)

    assert "manual sort none:Region:nk (4): West, East, North, South" in lines, lines
    assert not any(line.startswith("sorts: ") for line in lines), lines
    assert not any("ascending" in line or "descending" in line for line in lines)


def test_natural_sort_still_shows_its_direction(
    sheet_workbook: Callable[..., Path], run_tool: Callable[..., str]
) -> None:
    path = sheet_workbook(["Region"], ["Amount"])
    _sort(run_tool, path, direction="ASC")

    lines = _lines(run_tool, path)

    assert "sorts: none:Region:nk ascending" in lines, lines
    assert not any(line.startswith("manual sort ") for line in lines), lines


def test_reference_line_shows_its_label_text(
    sheet_workbook: Callable[..., Path], run_tool: Callable[..., str]
) -> None:
    path = sheet_workbook(["Region"], ["Amount"])
    added = run_tool(
        tableau_add_reference_line,
        AddReferenceLineInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        axis_field="Amount",
        label_text="Target",
    )
    assert added.startswith("Added refline"), added

    lines = _lines(run_tool, path)

    assert (
        'reference lines: refline0 on sum:Amount:qk, label "Target", value average'
        in lines
    ), lines


def test_sheet_without_settings_keeps_its_details(
    sheet_workbook: Callable[..., Path], run_tool: Callable[..., str]
) -> None:
    path = sheet_workbook(["Region"], ["Amount"])

    lines = _lines(run_tool, path)

    assert lines == [
        "Sheet 1 (datasource Sales)",
        "rows: none:Region:nk",
        "columns: sum:Amount:qk",
        "marks: Automatic",
    ], lines


def test_long_manual_order_wraps(
    sheet_workbook: Callable[..., Path], run_tool: Callable[..., str]
) -> None:
    path = sheet_workbook(["Region"], ["Amount"])
    order = [f"Region number {i:03}" for i in range(200)]
    _sort(run_tool, path, sort_type="manual", manual_order=order)

    lines = _lines(run_tool, path)

    wrapped = [line for line in lines if line.startswith(("manual sort ", "  "))]
    assert wrapped[0].startswith("manual sort none:Region:nk (200): Region number 000")
    assert len(wrapped) > 1, lines
    assert all(len(line) <= LINE_CHARS for line in wrapped), lines
    shown = " ".join(line.strip() for line in wrapped).split(": ", 1)[1]
    assert shown.split(", ") == order


def _axis(run_tool: Callable[..., str], path: Path, **fields: object) -> None:
    reply = run_tool(
        tableau_set_axis,
        SetAxisInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        **fields,
    )
    assert reply.startswith("Set ax"), reply


def test_axis_title_and_fixed_range_are_shown(
    sheet_workbook: Callable[..., Path], run_tool: Callable[..., str]
) -> None:
    path = sheet_workbook(["Region"], ["Amount"])
    _axis(
        run_tool,
        path,
        field_name="Amount",
        title="Revenue",
        fixed_range_min=0,
        fixed_range_max=1000,
    )
    _axis(run_tool, path, title="")

    lines = _lines(run_tool, path)

    assert lines[-2:] == [
        'axis sum:Amount:qk: title "Revenue", range 0.0 to 1000.0',
        "axes: title hidden",
    ], lines


def test_axis_with_only_a_lower_bound_is_shown(
    sheet_workbook: Callable[..., Path], run_tool: Callable[..., str]
) -> None:
    path = sheet_workbook(["Region"], ["Amount"])
    _axis(run_tool, path, field_name="Amount", fixed_range_min=5)

    assert "axis sum:Amount:qk: from 5.0" in _lines(run_tool, path)


def test_axis_without_title_or_range_keeps_the_details(
    sheet_workbook: Callable[..., Path], run_tool: Callable[..., str]
) -> None:
    path = sheet_workbook(["Region"], ["Amount"])
    _axis(run_tool, path, field_name="Amount", hide_gridlines=True)

    assert not any(line.startswith("axis") for line in _lines(run_tool, path))


def _legend(run_tool: Callable[..., str], path: Path, visible: bool) -> None:
    reply = run_tool(
        tableau_set_legend,
        SetLegendInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        legend_type="color",
        visible=visible,
    )
    assert reply.startswith(("Set legend", "No change")), reply


def test_legend_hidden_then_shown_is_read_back(
    sheet_workbook: Callable[..., Path], run_tool: Callable[..., str]
) -> None:
    path = sheet_workbook(["Region"], ["Amount"])
    added = run_tool(
        tableau_add_encoding,
        AddEncodingInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        encoding_type="color",
        field_name="Region",
    )
    assert added.startswith("Added"), added

    _legend(run_tool, path, visible=False)
    hidden = _lines(run_tool, path)
    _legend(run_tool, path, visible=True)
    shown = _lines(run_tool, path)

    assert "legends: color none:Region:nk hidden" in hidden, hidden
    assert "legends: color none:Region:nk shown" in shown, shown


@pytest.mark.parametrize(
    ("compute_using", "using"),
    [(["Region"], "Region"), (["Region", "Order Date"], "Region, Order Date")],
)
def test_table_calculation_on_a_sheet_shows_its_compute_using(
    sheet_workbook: Callable[..., Path],
    run_tool: Callable[..., str],
    compute_using: list[str],
    using: str,
) -> None:
    path = sheet_workbook(["Region"], ["Amount"])
    added = run_tool(
        tableau_add_calculated_field,
        AddCalculatedFieldInput,
        filepath=str(path),
        field_name="Running Total",
        formula="RUNNING_SUM(SUM([Amount]))",
        compute_using=compute_using,
    )
    internal = added.split("(", 1)[1].split(")", 1)[0].strip("[]")
    created = run_tool(
        tableau_create_worksheet,
        CreateWorksheetInput,
        filepath=str(path),
        worksheet_name="Sheet 2",
        rows=["Region"],
        cols=["Running Total"],
    )
    assert "Created worksheet" in created, created

    lines = _lines(run_tool, path, "Sheet 2")

    assert f"compute using {internal}: {using}" in lines, lines


def test_compute_using_set_on_the_sheet_wins_over_the_field_default(
    sheet_workbook: Callable[..., Path], run_tool: Callable[..., str]
) -> None:
    path = sheet_workbook(["Region"], ["Amount"])
    added = run_tool(
        tableau_add_calculated_field,
        AddCalculatedFieldInput,
        filepath=str(path),
        field_name="Running Total",
        formula="RUNNING_SUM(SUM([Amount]))",
        compute_using=["Region"],
    )
    internal = added.split("(", 1)[1].split(")", 1)[0].strip("[]")
    run_tool(
        tableau_create_worksheet,
        CreateWorksheetInput,
        filepath=str(path),
        worksheet_name="Sheet 2",
        rows=["Region"],
        cols=["Running Total"],
    )
    # As Tableau writes Compute Using edited on the sheet: on the field's instance
    root = state.context.workbooks[_check_path(str(path))].getroot()
    [instance] = [
        inst
        for ws in root.iterfind("worksheets/worksheet[@name='Sheet 2']")
        for inst in ws.iter("column-instance")
        if inst.get("column") == f"[{internal}]"
    ]
    etree.SubElement(instance, "table-calc").set("ordering-type", "Columns")

    lines = _lines(run_tool, path, "Sheet 2")

    assert f"compute using {internal}: Columns" in lines, lines
    assert f"compute using {internal}: Region" not in lines, lines
