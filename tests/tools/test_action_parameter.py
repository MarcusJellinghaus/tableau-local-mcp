"""The change-parameter action: creating, listing, removing and refusing it."""

import asyncio
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp import state
from tableau_local_mcp.tools.actions import (
    AddActionInput,
    ListActionsInput,
    RemoveActionInput,
    add_action,
    list_actions,
    remove_action,
)
from tableau_local_mcp.tools.calc_fields import (
    AddCalculatedFieldInput,
    RemoveCalculatedFieldInput,
    add_calculated_field,
    remove_calculated_field,
)
from tableau_local_mcp.tools.dashboards import (
    CreateDashboardInput,
    create_dashboard,
)
from tableau_local_mcp.tools.field_properties import (
    SetFieldPropertiesInput,
    modify_field,
)
from tableau_local_mcp.tools.filters_worksheet import (
    AddWorksheetFilterInput,
    add_worksheet_filter,
)
from tableau_local_mcp.tools.parameters import (
    AddParameterInput,
    RemoveParameterInput,
    add_parameter,
    remove_parameter,
)
from tableau_local_mcp.tools.sets import AddSetInput, add_set
from tableau_local_mcp.tools.worksheet_shelves import (
    ModifyShelvesInput,
    modify_shelves,
)
from tableau_local_mcp.tools.worksheets_create import (
    CreateWorksheetInput,
    create_worksheet,
)
from tableau_local_mcp.workbook_io import _check_path
from tableau_local_mcp.xml_order import _manifest_has

Errors = Callable[[Path], list[str]]
Run = Callable[..., str]

_ACTION = "actions/edit-parameter-action"


def _root(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


def _shelves(run_tool: Run, path: Path, sheet: str, **shelves: list[str]) -> None:
    run_tool(
        modify_shelves,
        ModifyShelvesInput,
        file_path=str(path),
        worksheet_name=sheet,
        **shelves,
    )


@pytest.fixture
def book(action_workbook: Path, run_tool: Run) -> Path:
    """The action workbook with a text, a number and a date parameter."""
    for name, data_type, value in (
        ("p Region", "string", '"West"'),
        ("p Amount", "real", "0"),
        ("p Date", "date", "2027-01-01"),
    ):
        run_tool(
            add_parameter,
            AddParameterInput,
            file_path=str(action_workbook),
            parameter_name=name,
            data_type=data_type,
            current_value=value,
            allowable_values="all",
        )
    return action_workbook


def _add(path: Path, **kwargs: Any) -> str:
    fields: dict[str, Any] = {
        "file_path": str(path),
        "dashboard_name": "Dash",
        "action_name": "Choose",
        "action_type": "change-parameter",
        "source_worksheets": ["Sheet 1"],
        "parameter_name": "p Region",
        "field_name": "Region",
        **kwargs,
    }
    reply: str = asyncio.run(add_action(AddActionInput.model_validate(fields)))
    return reply


def _list(path: Path) -> str:
    params = ListActionsInput.model_validate({"file_path": str(path)})
    reply: str = asyncio.run(list_actions(params))
    return reply


def _written(path: Path) -> tuple[str | None, str | None, str | None]:
    """Return the action's aggregation, source field and clear value."""
    action = _root(path).find(_ACTION)
    assert action is not None
    agg = action.find("agg-type")
    clear = action.find("clear-option")
    source = action.find("params/param[@name='source-field']")
    assert agg is not None and clear is not None and source is not None
    return agg.get("type"), source.get("value"), clear.get("value")


def test_create_list_and_remove(
    book: Path, run_tool: Run, schema_errors: Errors
) -> None:
    assert _add(book) == "Added action 'Choose'."

    action = _root(book).find(_ACTION)
    assert action is not None
    assert [child.tag for child in action] == [
        "activation",
        "source",
        "agg-type",
        "clear-option",
        "params",
    ]
    clear = action.find("clear-option")
    assert clear is not None
    assert dict(clear.items()) == {"type": "do-nothing", "value": "s:LROOT:"}
    target = action.find("params/param[@name='target-parameter']")
    assert target is not None
    column = _root(book).find(
        "datasources/datasource[@name='Parameters']/column[@caption='p Region']"
    )
    assert column is not None
    assert target.get("value") == f"[Parameters].{column.get('name')}"
    assert _written(book) == ("attr", "[federated.sales].[none:Region:nk]", "s:LROOT:")
    assert _manifest_has(_root(book), "ParameterAction")
    assert _manifest_has(_root(book), "ParameterActionClearSelection")
    assert schema_errors(book) == []
    assert _list(book) == (
        "1 actions\nChoose: Change Parameter, On Select; Sheet 1;"
        " Field [federated.sales].[none:Region:nk]; Parameter p Region;"
        " Aggregation none"
    )

    run_tool(
        remove_action, RemoveActionInput, file_path=str(book), action_name="choose"
    )
    assert _root(book).find(_ACTION) is None


@pytest.mark.parametrize(
    ("kwargs", "agg", "instance", "clear"),
    [
        ({}, "sum", "sum:Amount:qk", "r:::1"),
        ({"aggregation": "AVG"}, "average", "sum:Amount:qk", "r:::1"),
        ({"aggregation": "median"}, "median", "sum:Amount:qk", "r:::1"),
        ({"field_name": "sum:Amount:qk"}, "sum", "sum:Amount:qk", "r:::1"),
        (
            {"field_name": "Region", "aggregation": "count"},
            "count",
            "none:Region:nk",
            "r:::1",
        ),
        (
            {"field_name": "Region", "aggregation": "countd"},
            "count-d",
            "none:Region:nk",
            "r:::1",
        ),
    ],
)
def test_aggregation_into_a_number_parameter(
    book: Path,
    schema_errors: Errors,
    kwargs: dict[str, str],
    agg: str,
    instance: str,
    clear: str,
) -> None:
    _add(book, **{"parameter_name": "p Amount", "field_name": "Amount", **kwargs})

    assert _written(book) == (agg, f"[federated.sales].[{instance}]", clear)
    assert schema_errors(book) == []
    word = {"average": "avg", "count-d": "countd"}.get(agg, agg)
    assert _list(book).endswith(f"; Aggregation {word}")


def test_date_truncation_feeds_a_date_parameter(
    book: Path, run_tool: Run, schema_errors: Errors
) -> None:
    _shelves(run_tool, book, "Sheet 1", add_columns=["tmn:Order Date:qk"])

    _add(book, parameter_name="p Date", field_name="Order Date")

    assert _written(book) == ("attr", "[federated.sales].[tmn:Order Date:qk]", None)
    assert schema_errors(book) == []


def test_measure_values_source(book: Path, run_tool: Run) -> None:
    run_tool(
        create_worksheet,
        CreateWorksheetInput,
        file_path=str(book),
        worksheet_name="Totals",
        columns=["Region"],
        measure_values=["Amount"],
    )
    run_tool(
        create_dashboard,
        CreateDashboardInput,
        file_path=str(book),
        dashboard_name="Board",
        worksheets=[{"worksheet_name": "Totals"}],
    )

    _add(
        book,
        dashboard_name="Board",
        source_worksheets=["Totals"],
        parameter_name="p Amount",
        field_name="Amount",
    )

    assert _written(book) == ("sum", "[federated.sales].[sum:Amount:qk]", "r:::1")


def test_several_source_sheets(book: Path) -> None:
    _add(book, source_worksheets=["Sheet 1", "Sheet 2"])

    assert _written(book)[1] == "[federated.sales].[none:Region:nk]"


def _refused(path: Path, message: str, **kwargs: Any) -> None:
    before = etree.tostring(_root(path))
    with pytest.raises(ToolFailure, match=message):
        _add(path, **kwargs)
    assert etree.tostring(_root(path)) == before


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"parameter_name": None}, "parameter_name is required"),
        ({"field_name": None}, "field_name is required"),
        ({"target_worksheets": ["Sheet 2"]}, "target_worksheets is not used"),
        ({"target_sheet_name": "Sheet 4"}, "target_sheet_name is not used"),
        ({"field_mappings": {"Region": "Region"}}, "field_mappings is not used"),
        ({"url": "https://example.com"}, "url is not used"),
        ({"highlight_fields": ["Region"]}, "highlight_fields is not used"),
        ({"parameter_name": "Nope"}, "Parameter 'Nope' not found"),
        ({"field_name": "Nope"}, "Field 'Nope' not found"),
        ({"aggregation": "total"}, "Unknown aggregation 'total'"),
        ({"parameter_name": "p Amount"}, "gives text"),
        ({"parameter_name": "p Date"}, "gives text"),
        ({"field_name": "Amount"}, "gives a number"),
        ({"field_name": "Order Date"}, "is not on .*: Sheet 1"),
        (
            {"parameter_name": "p Amount", "aggregation": "sum"},
            "needs a number",
        ),
        ({"field_name": "sum:Amount:qk", "aggregation": "x"}, "Unknown aggregation"),
        (
            {"parameter_name": "p Amount", "field_name": "avg:Amount:qk"},
            "is not on .*: Sheet 1",
        ),
    ],
)
def test_refused_inputs(book: Path, kwargs: dict[str, Any], message: str) -> None:
    _refused(book, message, **kwargs)


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"parameter_name": "p"}, "parameter_name is not used by filter actions"),
        ({"field_name": "Region"}, "field_name is not used by filter actions"),
        ({"aggregation": "sum"}, "aggregation is not used by filter actions"),
    ],
)
def test_other_types_refuse_the_parameter_inputs(
    book: Path, kwargs: dict[str, str], message: str
) -> None:
    _refused(
        book,
        message,
        action_type="filter",
        target_worksheets=["Sheet 2"],
        **{"parameter_name": None, "field_name": None, **kwargs},
    )


def test_set_is_refused(book: Path, run_tool: Run) -> None:
    run_tool(
        add_set,
        AddSetInput,
        file_path=str(book),
        set_name="Top",
        field_name="Region",
        members=["East"],
    )

    _refused(book, "'Top' is a set", field_name="Top")


def test_date_part_is_refused(book: Path, run_tool: Run) -> None:
    _shelves(run_tool, book, "Sheet 1", add_columns=["yr:Order Date:ok"])

    _refused(
        book,
        "date part",
        parameter_name="p Amount",
        field_name="Order Date",
        aggregation="count",
    )


def test_field_missing_on_one_sheet_is_refused(book: Path, run_tool: Run) -> None:
    _shelves(run_tool, book, "Sheet 1", add_columns=["tmn:Order Date:qk"])

    _refused(
        book,
        "is not on .*: Sheet 2, Sheet 3[.]",
        source_worksheets=["Sheet 1", "Sheet 2", "Sheet 3"],
        parameter_name="p Date",
        field_name="Order Date",
    )


def test_field_only_in_a_filter_is_refused(book: Path, run_tool: Run) -> None:
    run_tool(
        create_worksheet,
        CreateWorksheetInput,
        file_path=str(book),
        worksheet_name="Filtered",
        rows=["Amount"],
    )
    run_tool(
        add_worksheet_filter,
        AddWorksheetFilterInput,
        file_path=str(book),
        worksheet_name="Filtered",
        field_name="Region",
        values=["East"],
    )
    run_tool(
        create_dashboard,
        CreateDashboardInput,
        file_path=str(book),
        dashboard_name="Board",
        worksheets=[{"worksheet_name": "Filtered"}],
    )

    _refused(
        book,
        "is not on .*: Filtered",
        dashboard_name="Board",
        source_worksheets=["Filtered"],
    )


def test_differing_forms_are_refused(book: Path, run_tool: Run) -> None:
    _shelves(run_tool, book, "Sheet 2", rows=["avg:Amount:qk"])

    _refused(
        book,
        r"Sheet 1 \(sum:Amount:qk\), Sheet 2 \(avg:Amount:qk\)",
        source_worksheets=["Sheet 1", "Sheet 2"],
        parameter_name="p Amount",
        field_name="Amount",
    )


def _add_ratio(run_tool: Run, path: Path) -> None:
    run_tool(
        add_calculated_field,
        AddCalculatedFieldInput,
        file_path=str(path),
        field_name="Ratio",
        formula="SUM([Amount]) / 2",
    )
    _shelves(run_tool, path, "Sheet 1", add_rows=["Ratio"])


def test_aggregated_calculated_field(book: Path, run_tool: Run) -> None:
    _add_ratio(run_tool, book)
    _refused(
        book,
        "already aggregated",
        parameter_name="p Amount",
        field_name="Ratio",
        aggregation="sum",
    )

    _add(book, parameter_name="p Amount", field_name="Ratio", aggregation="none")

    assert _written(book)[0] == "attr"


def test_removing_a_used_calculated_field_is_refused(book: Path, run_tool: Run) -> None:
    _add_ratio(run_tool, book)
    _add(book, parameter_name="p Amount", field_name="Ratio")
    _shelves(run_tool, book, "Sheet 1", rows=["Amount"])

    with pytest.raises(ToolFailure, match="Choose"):
        run_tool(
            remove_calculated_field,
            RemoveCalculatedFieldInput,
            file_path=str(book),
            field_name="Ratio",
        )


def test_removing_the_parameter_is_refused(book: Path, run_tool: Run) -> None:
    _add(book)

    with pytest.raises(ToolFailure, match="Choose"):
        run_tool(
            remove_parameter,
            RemoveParameterInput,
            file_path=str(book),
            parameter_name="p Region",
        )


def test_renaming_the_field_keeps_the_action_valid(
    book: Path, run_tool: Run, schema_errors: Errors
) -> None:
    _add(book)

    run_tool(
        modify_field,
        SetFieldPropertiesInput,
        file_path=str(book),
        field_name="Region",
        new_name="Area",
    )

    source = _written(book)[1]
    assert source is not None
    instance = source.split("].", 1)[1]
    assert _root(book).find(f".//column-instance[@name='{instance}']") is not None
    assert schema_errors(book) == []
    _add(book, action_name="Again", field_name="Area")
