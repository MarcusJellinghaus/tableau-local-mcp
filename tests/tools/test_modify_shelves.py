"""modify_shelves: replace, add to or swap Rows and Columns, and the refused mixes."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import ValidationError
from two_datasources import TWO_DATASOURCES_TWB

from tableau_local_mcp import state
from tableau_local_mcp.tools.worksheet_shelves import (
    ModifyShelvesInput,
    modify_shelves,
)
from tableau_local_mcp.tools.worksheets_create import (
    CreateWorksheetInput,
    create_worksheet,
)
from tableau_local_mcp.workbook_io import _check_path, _parse_workbook, _tree_hash

RunTool = Callable[..., str]

_AMOUNT = "[federated.a].[sum:Amount:qk]"
_REGION = "[federated.a].[none:Region:nk]"
_PLAN_AMOUNT = "[federated.b].[sum:Amount:qk]"
_VALUES = "[federated.a].[Multiple Values]"


@pytest.fixture
def path(write_twb: Callable[[str], Path]) -> Path:
    """TWO_DATASOURCES_TWB: Sheet 1 of Sales, Sheet 2 of Plan, Blend of both."""
    return write_twb(TWO_DATASOURCES_TWB)


def _shelves(run_tool: RunTool, path: Path, sheet: str = "Sheet 1", **args: Any) -> str:
    return run_tool(
        modify_shelves,
        ModifyShelvesInput,
        file_path=str(path),
        worksheet_name=sheet,
        **args,
    )


def _tree(path: Path) -> etree._ElementTree:
    return state.context.workbooks[_check_path(str(path))]


def _table(path: Path, sheet: str = "Sheet 1") -> etree._Element:
    table = _tree(path).getroot().find(f"worksheets/worksheet[@name='{sheet}']/table")
    assert table is not None
    return table


def _instances(path: Path, sheet: str, ds_name: str) -> set[str | None]:
    deps = _table(path, sheet).findall(
        f"view/datasource-dependencies[@datasource='{ds_name}']"
    )
    return {ci.get("name") for d in deps for ci in d.findall("column-instance")}


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (
            {"rows": ["Region"], "add_rows": ["Amount"]},
            "rows replaces the shelf and add_rows adds to it; give only one.",
        ),
        (
            {"columns": [], "add_columns": ["Amount"]},
            "columns replaces the shelf and add_columns adds to it; give only one.",
        ),
        *(
            (
                {"swap": True, key: ["Region"]},
                f"swap can't be combined with {key}: the order of the changes would"
                " be a guess. Make two calls.",
            )
            for key in ("rows", "columns", "add_rows", "add_columns")
        ),
        (
            {},
            "No changes specified. Provide rows, columns, add_rows, add_columns,"
            " swap or measure_values.",
        ),
        ({"data_source_name": "Sales"}, "No changes specified."),
        ({"measure_values": []}, "measure_values needs at least one measure."),
    ],
    ids=[
        "rows_and_add_rows",
        "columns_and_add_columns",
        "swap_and_rows",
        "swap_and_columns",
        "swap_and_add_rows",
        "swap_and_add_columns",
        "no_input",
        "datasource_only",
        "empty_measure_values",
    ],
)
def test_refused_inputs_change_nothing(
    run_tool: RunTool, path: Path, args: dict[str, Any], message: str
) -> None:
    before = _tree_hash(_parse_workbook(str(path)))
    with pytest.raises(ToolFailure) as caught:
        _shelves(run_tool, path, **args)
    assert str(caught.value).startswith(message), caught.value
    assert _tree_hash(_tree(path)) == before


@pytest.mark.parametrize("name", ["cols", "add_cols", "clear_rows", "measure_filter"])
def test_unknown_input_is_refused(path: Path, name: str) -> None:
    with pytest.raises(ValidationError, match=name):
        ModifyShelvesInput.model_validate(
            {"file_path": str(path), "worksheet_name": "Sheet 1", name: ["Region"]}
        )


def test_empty_rows_clear_the_shelf(run_tool: RunTool, path: Path) -> None:
    reply = _shelves(run_tool, path, rows=[])
    assert reply == "Modified shelves of 'Sheet 1'."
    assert _table(path).findtext("rows") == ""
    assert _table(path).findtext("cols") == _REGION


def test_replace_and_add_in_one_call(run_tool: RunTool, path: Path) -> None:
    _shelves(run_tool, path, rows=["Region"], add_columns=["Amount"])
    assert _table(path).findtext("rows") == _REGION
    assert _table(path).findtext("cols") == f"({_REGION} / {_AMOUNT})"


def test_add_rows_keeps_a_shared_axis(
    run_tool: RunTool, write_twb: Callable[[str], Path]
) -> None:
    """A shelf text only Tableau writes stays as it is; the new field nests after it."""
    shared = "([federated.a].[sum:Amount:qk] + [federated.a].[sum:Cost:qk])"
    path = write_twb(
        TWO_DATASOURCES_TWB.replace(
            f"<rows>{_AMOUNT}</rows>", f"<rows>{shared}</rows>", 1
        )
    )
    _shelves(run_tool, path, add_rows=["Region"])
    assert _table(path).findtext("rows") == f"({shared} / {_REGION})"


def test_add_rows_takes_a_quick_table_calculation(
    run_tool: RunTool, path: Path
) -> None:
    _shelves(run_tool, path, add_rows=["pcto:sum:Amount:qk"])
    assert _table(path).findtext("rows") == (
        f"({_AMOUNT} + [federated.a].[pcto:sum:Amount:qk])"
    )
    assert "[pcto:sum:Amount:qk]" in _instances(path, "Sheet 1", "federated.a")


@pytest.mark.parametrize("key", ["rows", "add_rows"])
@pytest.mark.parametrize("field", [_PLAN_AMOUNT, "[Plan].[sum:Amount:qk]"])
def test_field_of_a_second_datasource_is_accepted(
    run_tool: RunTool, path: Path, key: str, field: str
) -> None:
    args: dict[str, Any] = {key: [field]}
    reply = _shelves(run_tool, path, **args)
    assert reply == "Modified shelves of 'Sheet 1'.", reply
    assert _PLAN_AMOUNT in (_table(path).findtext("rows") or "")
    assert "[sum:Amount:qk]" in _instances(path, "Sheet 1", "federated.b")


def test_data_source_name_applies_to_bare_names(run_tool: RunTool, path: Path) -> None:
    with pytest.raises(
        ToolFailure,
        match=r"^Field 'Target' not found in datasource\. list_fields shows the names\.$",
    ):
        _shelves(run_tool, path, add_columns=["Target"])

    reply = _shelves(run_tool, path, add_columns=["Target"], data_source_name="Plan")

    assert reply == "Modified shelves of 'Sheet 1'.", reply
    assert _table(path).findtext("cols") == (
        f"({_REGION} / [federated.b].[sum:Calculation_7:qk])"
    )


def test_picked_datasource_is_named(run_tool: RunTool, path: Path) -> None:
    """Both datasources of Blend hold Amount; the reply says which one the tool took."""
    reply = _shelves(run_tool, path, "Blend", rows=["Amount"])
    assert reply == "Modified shelves of 'Blend'. Datasource: 'Sales'."
    assert _table(path, "Blend").findtext("rows") == _AMOUNT


def test_swap_puts_a_missing_shelf_at_its_place(
    run_tool: RunTool, write_twb: Callable[[str], Path]
) -> None:
    """Sheet 2 has no <cols> but a <pages> after <rows>: <cols> goes between them."""
    twb = TWO_DATASOURCES_TWB.replace(
        f"<rows>{_PLAN_AMOUNT}</rows>\n        <cols></cols>",
        f"<rows>{_PLAN_AMOUNT}</rows>\n        <pages />",
        1,
    )
    assert twb != TWO_DATASOURCES_TWB
    path = write_twb(twb)

    _shelves(run_tool, path, "Sheet 2", swap=True)

    table = _table(path, "Sheet 2")
    assert [c.tag for c in table][-3:] == ["rows", "cols", "pages"]
    assert table.findtext("rows") == ""
    assert table.findtext("cols") == _PLAN_AMOUNT


def test_swap_twice_restores_the_shelves(run_tool: RunTool, path: Path) -> None:
    _shelves(run_tool, path, swap=True)
    assert _table(path).findtext("rows") == _REGION
    assert _table(path).findtext("cols") == _AMOUNT
    _shelves(run_tool, path, swap=True)
    assert _table(path).findtext("rows") == _AMOUNT


def test_replacing_measure_values_is_noted(
    run_tool: RunTool, write_twb: Callable[[str], Path]
) -> None:
    path = write_twb(TWO_DATASOURCES_TWB)
    run_tool(
        create_worksheet,
        CreateWorksheetInput,
        file_path=str(path),
        worksheet_name="Chart",
        data_source_name="Sales",
        columns=["Region"],
        mark_type="Bar",
        measure_values=["Amount", "Cost"],
    )
    assert _table(path, "Chart").findtext("rows") == _VALUES

    reply = _shelves(run_tool, path, "Chart", rows=["Amount"], columns=["Region"])

    assert reply == (
        "Modified shelves of 'Chart'. Datasource: 'Sales'. Measure Values left Rows."
    )
    assert _table(path, "Chart").findtext("rows") == _AMOUNT


def test_the_same_rows_twice_is_no_change(run_tool: RunTool, path: Path) -> None:
    _shelves(run_tool, path, rows=["Region", "Amount"])
    before = _tree_hash(_tree(path))

    reply = _shelves(run_tool, path, rows=["Region", "Amount"])

    assert reply == "No change: the shelves of 'Sheet 1' already look like this."
    assert _tree_hash(_tree(path)) == before


def test_worksheet_name_in_another_case(run_tool: RunTool, path: Path) -> None:
    reply = _shelves(run_tool, path, "sheet 1", rows=["Region"])
    assert reply == "Modified shelves of 'Sheet 1'. Datasource: 'Sales'."
    assert _table(path).findtext("rows") == _REGION
