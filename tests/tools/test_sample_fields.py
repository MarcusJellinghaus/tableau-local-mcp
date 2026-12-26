"""Field lookups on a copy of the sample workbook, whose CSV fields live only in <connection>."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree

from tableau_local_mcp.models_common import DatasourceSelector
from tableau_local_mcp.tools import (
    actions,
    annotations,
    dashboards,
    encodings,
    field_organization,
    field_properties,
    filters_worksheet,
    formatting,
    tooltips,
    workbook,
    worksheets_combo,
    worksheets_create,
    worksheets_modify,
)
from tableau_local_mcp.workbook_io import _parse_workbook

DS = "federated.07fu49913oy1311csguh715cu05l"
Errors = Callable[[Path], list[str]]
Run = Callable[..., str]


def _root(path: Path) -> etree._Element:
    return _parse_workbook(str(path)).getroot()


def _connection(path: Path) -> bytes:
    """The datasource's <connection>, which holds the raw columns."""
    connection = _root(path).find(f"datasources/datasource[@name='{DS}']/connection")
    assert connection is not None
    return etree.tostring(connection)


def _sheet(path: Path, name: str) -> etree._Element:
    ws = next(
        w for w in _root(path).findall("worksheets/worksheet") if w.get("name") == name
    )
    return ws


def _deps(path: Path, sheet: str) -> etree._Element:
    deps = _sheet(path, sheet).find("table/view/datasource-dependencies")
    assert deps is not None
    return deps


def _dep_column(path: Path, sheet: str, name: str) -> dict[str, str]:
    columns = [c for c in _deps(path, sheet).findall("column") if c.get("name") == name]
    assert len(columns) == 1, [c.get("name") for c in columns]
    return {str(k): str(v) for k, v in columns[0].attrib.items()}


def _shelf(path: Path, sheet: str, shelf: str) -> str:
    return _sheet(path, sheet).findtext(f"table/{shelf}") or ""


def _ok(reply: str) -> None:
    assert not reply.startswith("Error"), reply


def _create(run_tool: Run, path: Path, name: str, **fields: Any) -> None:
    _ok(
        run_tool(
            worksheets_create.tableau_create_worksheet,
            worksheets_create.CreateWorksheetInput,
            filepath=str(path),
            worksheet_name=name,
            **fields,
        )
    )


def test_untouched_sample_is_schema_valid(
    sample: Callable[..., Path], schema_errors: Errors
) -> None:
    path = sample()
    _parse_workbook(str(path))
    assert schema_errors(path) == []


def test_create_worksheet_with_all_four_fields(
    sample: Callable[..., Path], run_tool: Run, schema_errors: Errors
) -> None:
    path = sample()
    before = _connection(path)

    _create(
        run_tool,
        path,
        "All",
        rows=["Product", "Order Date"],
        cols=["Amount"],
        color="Region",
    )

    assert _shelf(path, "All", "rows") == (
        f"([{DS}].[none:Product:nk] / [{DS}].[none:Order Date:ok])"
    )
    assert _shelf(path, "All", "cols") == f"[{DS}].[sum:Amount:qk]"
    color = _sheet(path, "All").find("table/panes/pane/encodings/color")
    assert color is not None
    assert color.get("column") == f"[{DS}].[none:Region:nk]"
    for name in ("[Amount]", "[Product]"):
        assert _dep_column(path, "All", name) == _dep_column(path, "Sheet 1", name)
    order_date = _dep_column(path, "All", "[Order Date]")
    assert (order_date["role"], order_date["type"]) == ("dimension", "ordinal")
    assert schema_errors(path) == []
    assert _connection(path) == before


def test_create_worksheet_measure_filter_uses_sum(
    sample: Callable[..., Path], run_tool: Run
) -> None:
    path = sample()
    before = _connection(path)

    _create(run_tool, path, "Grid", measure_filter=["Amount"])

    members = [
        g.get("member")
        for g in _sheet(path, "Grid").iter("groupfilter")
        if g.get("function") == "member"
    ]
    assert members == [f'"[{DS}].[sum:Amount:qk]"']
    assert _connection(path) == before


def test_explicit_avg_prefix_gets_measure_column(
    sample: Callable[..., Path], run_tool: Run
) -> None:
    path = sample()

    _create(run_tool, path, "Avg", cols=["avg:Amount:qk"])

    assert _shelf(path, "Avg", "cols") == f"[{DS}].[avg:Amount:qk]"
    assert _dep_column(path, "Avg", "[Amount]")["role"] == "measure"


def test_combo_chart(sample: Callable[..., Path], run_tool: Run) -> None:
    path = sample()
    before = _connection(path)

    _ok(
        run_tool(
            worksheets_combo.tableau_create_combo_chart,
            worksheets_combo.CreateComboChartInput,
            filepath=str(path),
            worksheet_name="Combo",
            dimensions=["Order Date"],
            measure_1="Amount",
            measure_2="avg:Amount:qk",
        )
    )

    assert _shelf(path, "Combo", "rows") == (
        f"([{DS}].[sum:Amount:qk] + [{DS}].[avg:Amount:qk])"
    )
    assert _shelf(path, "Combo", "cols") == f"[{DS}].[none:Order Date:ok]"
    assert _dep_column(path, "Combo", "[Amount]")["role"] == "measure"
    assert _dep_column(path, "Combo", "[Order Date]")["type"] == "ordinal"
    assert _connection(path) == before


def test_modify_worksheet(sample: Callable[..., Path], run_tool: Run) -> None:
    path = sample()
    before = _connection(path)

    _ok(
        run_tool(
            worksheets_modify.tableau_modify_worksheet,
            worksheets_modify.ModifyWorksheetInput,
            filepath=str(path),
            worksheet_name="Sheet 1",
            add_cols=["Amount"],
        )
    )

    assert _shelf(path, "Sheet 1", "cols") == f"[{DS}].[sum:Amount:qk]"
    assert _dep_column(path, "Sheet 1", "[Amount]")["role"] == "measure"
    assert _connection(path) == before


def test_reorder_shelves(sample: Callable[..., Path], run_tool: Run) -> None:
    path = sample()
    before = _connection(path)

    _ok(
        run_tool(
            worksheets_modify.tableau_reorder_shelves,
            worksheets_modify.ReorderShelvesInput,
            filepath=str(path),
            worksheet_name="Sheet 1",
            rows=["Order Date"],
            cols=["Amount"],
        )
    )

    assert _shelf(path, "Sheet 1", "rows") == f"[{DS}].[none:Order Date:ok]"
    assert _shelf(path, "Sheet 1", "cols") == f"[{DS}].[sum:Amount:qk]"
    order_date = _dep_column(path, "Sheet 1", "[Order Date]")
    assert (order_date["role"], order_date["type"]) == ("dimension", "ordinal")
    assert _connection(path) == before


def _add_encoding(run_tool: Run, path: Path, enc: str, field: str, **more: Any) -> str:
    reply = run_tool(
        encodings.tableau_add_encoding,
        encodings.AddEncodingInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        encoding_type=enc,
        field_name=field,
        **more,
    )
    _ok(reply)
    return reply


def test_add_encoding_with_avg(sample: Callable[..., Path], run_tool: Run) -> None:
    path = sample()
    before = _connection(path)

    _add_encoding(run_tool, path, "size", "Amount", aggregation="avg")

    size = _sheet(path, "Sheet 1").find("table/panes/pane/encodings/size")
    assert size is not None
    assert size.get("column") == f"[{DS}].[avg:Amount:qk]"
    assert _dep_column(path, "Sheet 1", "[Amount]")["role"] == "measure"
    assert _connection(path) == before


def test_add_worksheet_filter(sample: Callable[..., Path], run_tool: Run) -> None:
    path = sample()
    before = _connection(path)

    _ok(
        run_tool(
            filters_worksheet.tableau_add_worksheet_filter,
            filters_worksheet.AddWorksheetFilterInput,
            filepath=str(path),
            worksheet_name="Sheet 1",
            field_name="Amount",
            filter_type="quantitative",
            mode="min",
            min_value="100",
        )
    )

    filt = _sheet(path, "Sheet 1").find("table/view/filter")
    assert filt is not None
    assert filt.get("column") == f"[{DS}].[sum:Amount:qk]"
    assert _dep_column(path, "Sheet 1", "[Amount]")["role"] == "measure"
    assert _connection(path) == before


def test_add_reference_line(sample: Callable[..., Path], run_tool: Run) -> None:
    path = sample()
    before = _connection(path)

    _ok(
        run_tool(
            annotations.tableau_add_reference_line,
            annotations.AddReferenceLineInput,
            filepath=str(path),
            worksheet_name="Sheet 1",
            axis_field="Amount",
        )
    )

    line = next(_sheet(path, "Sheet 1").iter("reference-line"))
    assert line.get("axis-column") == f"[{DS}].[sum:Amount:qk]"
    assert line.get("value-column") == f"[{DS}].[sum:Amount:qk]"
    assert _connection(path) == before


def test_add_action_field_mapping(sample: Callable[..., Path], run_tool: Run) -> None:
    path = sample()
    _create(run_tool, path, "Sheet 2", rows=["Region"])
    _ok(
        run_tool(
            dashboards.tableau_create_dashboard,
            dashboards.CreateDashboardInput,
            filepath=str(path),
            dashboard_name="Dash",
            worksheets=[{"worksheet_name": "Sheet 1"}, {"worksheet_name": "Sheet 2"}],
        )
    )
    before = _connection(path)

    _ok(
        run_tool(
            actions.tableau_add_action,
            actions.AddActionInput,
            filepath=str(path),
            dashboard_name="Dash",
            action_name="Filter by date",
            action_type="filter",
            source_worksheets=["Sheet 1"],
            target_worksheets=["Sheet 2"],
            field_mappings={"Order Date": "Order Date"},
        )
    )

    link = next(_root(path).iter("link"))
    assert link.get("expression") == (
        f"tsl:Dash?%5B{DS}%5D.%5Bnone%3AOrder%20Date%3Aok%5D"
        f"~s0=<[{DS}].[none:Order Date:ok]~na>"
    )
    assert _connection(path) == before


def test_set_tooltip(sample: Callable[..., Path], run_tool: Run) -> None:
    path = sample()
    before = _connection(path)

    _ok(
        run_tool(
            tooltips.tableau_set_tooltip,
            tooltips.SetTooltipInput,
            filepath=str(path),
            worksheet_name="Sheet 1",
            tooltip_lines=[{"segments": [{"text": "<Amount>"}]}],
        )
    )

    runs = [r.text for r in _sheet(path, "Sheet 1").iter("run")]
    assert runs == [f"<[{DS}].[sum:Amount:qk]>"]
    assert _connection(path) == before


@pytest.mark.parametrize("field", ["Amount", "sum:Amount:qk"])
def test_set_axis_on_raw_measure(
    sample: Callable[..., Path], run_tool: Run, field: str
) -> None:
    path = sample()
    _ok(
        run_tool(
            worksheets_modify.tableau_modify_worksheet,
            worksheets_modify.ModifyWorksheetInput,
            filepath=str(path),
            worksheet_name="Sheet 1",
            add_cols=["Amount"],
        )
    )
    before = _connection(path)

    _ok(
        run_tool(
            formatting.tableau_set_axis,
            formatting.SetAxisInput,
            filepath=str(path),
            worksheet_name="Sheet 1",
            field_name=field,
            title="Total",
        )
    )

    formats = [
        f for f in _sheet(path, "Sheet 1").iter("format") if f.get("attr") == "title"
    ]
    assert [f.get("field") for f in formats] == [f"[{DS}].[sum:Amount:qk]"]
    assert _connection(path) == before


def test_name_with_bracket_gets_one_dependency_column(
    sample: Callable[..., Path], run_tool: Run, schema_errors: Errors
) -> None:
    path = sample(("name='Amount'", "name='Size [cm]'"))
    before = _connection(path)

    _add_encoding(run_tool, path, "detail", "sum:Size [cm]:qk")
    _add_encoding(run_tool, path, "color", "sum:Size [cm]:qk")

    column = _dep_column(path, "Sheet 1", "[Size [cm]]]")
    assert (column["role"], column["type"]) == ("measure", "quantitative")
    assert schema_errors(path) == []
    assert _connection(path) == before


def test_role_change_shows_in_references(
    sample: Callable[..., Path], run_tool: Run
) -> None:
    """New references use the converted role; existing sheets keep their old copy (known limit)."""
    path = sample()
    _ok(
        run_tool(
            field_properties.tableau_convert_field_role,
            field_properties.ConvertFieldRoleInput,
            filepath=str(path),
            field_name="Amount",
            new_role="dimension",
        )
    )

    _create(run_tool, path, "Dim", rows=["Amount"])
    _ok(
        run_tool(
            worksheets_modify.tableau_modify_worksheet,
            worksheets_modify.ModifyWorksheetInput,
            filepath=str(path),
            worksheet_name="Sheet 1",
            add_cols=["Amount"],
        )
    )
    _ok(
        run_tool(
            tooltips.tableau_set_tooltip,
            tooltips.SetTooltipInput,
            filepath=str(path),
            worksheet_name="Sheet 1",
            tooltip_lines=[{"segments": [{"text": "<Amount>"}]}],
        )
    )

    ref = f"[{DS}].[none:Amount:ok]"
    assert _shelf(path, "Dim", "rows") == ref
    assert _shelf(path, "Sheet 1", "cols") == ref
    runs = [r.text for r in _sheet(path, "Sheet 1").iter("run")]
    assert runs == [f"<{ref}>"]


def _field_rows(run_tool: Run, path: Path) -> list[tuple[str, str]]:
    """The (name, role) of each row of tableau_list_fields."""
    reply = run_tool(
        workbook.tableau_list_fields, DatasourceSelector, filepath=str(path)
    )
    _ok(reply)
    rows = [line.split(" | ") for line in reply.splitlines() if line.startswith("| ")]
    return [(row[1], row[3]) for row in rows[1:]]  # rows[0] is the header


def test_list_fields_lists_each_field_once(
    sample: Callable[..., Path], run_tool: Run
) -> None:
    path = sample()
    expected = {
        ("Amount", "measure"),
        ("Product", "dimension"),
        ("Region", "dimension"),
        ("Order Date", "dimension"),
    }

    before = _field_rows(run_tool, path)

    assert len(before) == 4, before
    assert set(before) == expected

    _ok(
        run_tool(
            field_properties.tableau_hide_field,
            field_properties.HideFieldInput,
            filepath=str(path),
            field_name="Product",
        )
    )

    after = _field_rows(run_tool, path)

    assert len(after) == 4, after
    assert set(after) == expected
    assert after[0] == ("Product", "dimension")


def test_list_fields_keeps_calculated_field_with_same_shown_name(
    sample: Callable[..., Path], run_tool: Run
) -> None:
    path = sample()
    _ok(
        run_tool(
            field_organization.tableau_add_table_calculation,
            field_organization.AddTableCalculationInput,
            filepath=str(path),
            field_name="Amount",
            formula="RUNNING_SUM(SUM([Amount]))",
        )
    )

    names = [name for name, _ in _field_rows(run_tool, path)]

    assert len(names) == 5, names
    assert names.count("Amount") == 2, names


def test_list_fields_name_with_bracket_is_one_field(
    sample: Callable[..., Path], run_tool: Run
) -> None:
    """The own column ``[Size [cm]]]`` and the raw column ``Size [cm]`` are one field."""
    # A dimension, unlike the raw real column, so the row shows the own column won
    own = (
        "<column datatype='real' name='[Size [cm]]]' role='dimension' type='ordinal' />"
    )
    path = sample(
        ("name='Amount'", "name='Size [cm]'"),
        ("<extract count", own + "<extract count"),
    )

    rows = _field_rows(run_tool, path)

    assert len(rows) == 4, rows
    assert [row for row in rows if row[0] == "Size [cm]"] == [
        ("Size [cm]", "dimension")
    ], rows


def test_list_fields_raw_name_in_brackets_stays_distinct(
    sample: Callable[..., Path], run_tool: Run
) -> None:
    """A raw column literally named ``[x]`` is another field than ``x``."""
    path = sample(("name='Product'", "name='[x]'"), ("name='Region'", "name='x'"))

    names = [name for name, _ in _field_rows(run_tool, path)]

    assert len(names) == 4, names
    assert {"[x]", "x"} <= set(names), names


def _windows(path: Path) -> list[etree._Element]:
    return _root(path).findall("windows/window[@class='worksheet']")


@pytest.mark.parametrize("hidden", [True, False])
def test_duplicate_worksheet_window_is_not_maximized(
    sample: Callable[..., Path], run_tool: Run, schema_errors: Errors, hidden: bool
) -> None:
    path = sample()
    source = next(w for w in _windows(path) if w.get("name") == "Sheet 1")
    assert source.get("maximized") == "true"

    _ok(
        run_tool(
            worksheets_create.tableau_duplicate_worksheet,
            worksheets_create.DuplicateWorksheetInput,
            filepath=str(path),
            source_worksheet="Sheet 1",
            new_name="Copy",
            hidden=hidden,
        )
    )

    windows = _windows(path)
    maximized = [w.get("name") for w in windows if w.get("maximized") == "true"]
    assert maximized == ["Sheet 1"]
    copy_win = next(w for w in windows if w.get("name") == "Copy")
    assert "maximized" not in copy_win.attrib
    assert (copy_win.get("hidden") == "true") is hidden
    assert schema_errors(path) == []
