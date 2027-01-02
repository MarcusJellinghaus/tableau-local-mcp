"""The fields a highlight action uses: written as captions, refused for the wrong kind."""

import asyncio
import copy
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp import state
from tableau_local_mcp.dashboard_xml import _add_zone
from tableau_local_mcp.describe.markdown import _describe_markdown
from tableau_local_mcp.tools.actions import (
    AddActionInput,
    ListActionsInput,
    add_action,
    list_actions,
)
from tableau_local_mcp.tools.sets import AddSetInput, add_set
from tableau_local_mcp.tools.worksheets_create import (
    CreateWorksheetInput,
    create_worksheet,
)
from tableau_local_mcp.workbook_io import _check_path
from tableau_local_mcp.xml_order import _insert_in_ds_order

Errors = Callable[[Path], list[str]]


def _root(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


def _snapshot(path: Path) -> bytes:
    return etree.tostring(state.context.workbooks[_check_path(str(path))])


def _try_add(path: Path, **kwargs: Any) -> str:
    fields: dict[str, Any] = {
        "file_path": str(path),
        "dashboard_name": "Dash",
        "action_name": "A",
        "action_type": "highlight",
        "source_worksheets": ["Sheet 1"],
        "target_worksheets": ["Sheet 2"],
        **kwargs,
    }
    reply: str = asyncio.run(add_action(AddActionInput.model_validate(fields)))
    return reply


def _params(path: Path) -> dict[str, str]:
    action = _root(path).find("./actions/action[@caption='A']")
    assert action is not None
    return {
        p.get("name", ""): p.get("value", "") for p in action.findall("command/param")
    }


def _column(path: Path, caption: str, **attrs: str) -> etree._Element:
    """Add a column with ``caption`` to datasource ``federated.sales``."""
    ds = _root(path).find("./datasources/datasource[@name='federated.sales']")
    assert ds is not None
    column = _insert_in_ds_order(ds, "column")
    column.set("caption", caption)
    defaults = {
        "datatype": "string",
        "name": f"[{caption}]",
        "role": "dimension",
        "type": "nominal",
    }
    for key, value in {**defaults, **attrs}.items():
        column.set(key, value)
    return column


def _list(path: Path) -> str:
    params = ListActionsInput.model_validate({"file_path": str(path)})
    reply: str = asyncio.run(list_actions(params))
    return reply


def test_highlight_field_writes_its_caption(
    action_workbook: Path, schema_errors: Errors
) -> None:
    reply = _try_add(action_workbook, highlight_fields=["Region"])
    assert reply == "Added action 'A'.", reply
    params = _params(action_workbook)
    assert params["field-captions"] == "Region"
    assert "special-fields" not in params
    assert list(params) == ["exclude", "field-captions", "target"]
    assert schema_errors(action_workbook) == []


@pytest.mark.parametrize("fields", [{}, {"highlight_fields": []}])
def test_without_highlight_fields_all_fields_are_used(
    action_workbook: Path, fields: dict[str, Any]
) -> None:
    _try_add(action_workbook, **fields)
    params = _params(action_workbook)
    assert params["special-fields"] == "all"
    assert "field-captions" not in params


@pytest.mark.parametrize(
    ("field", "caption"),
    [
        ("mn:Order Date:ok", "MONTH(Order Date)"),
        ("yr:Order Date:ok", "YEAR(Order Date)"),
        ("qr:Order Date:ok", "QUARTER(Order Date)"),
        ("wk:Order Date:ok", "WEEK(Order Date)"),
        ("dy:Order Date:ok", "DAY(Order Date)"),
    ],
)
def test_date_part_is_written_as_a_function(
    action_workbook: Path, schema_errors: Errors, field: str, caption: str
) -> None:
    _try_add(action_workbook, highlight_fields=[field])
    assert _params(action_workbook)["field-captions"] == caption
    assert schema_errors(action_workbook) == []


def test_several_fields_are_joined_without_duplicates(action_workbook: Path) -> None:
    _try_add(
        action_workbook,
        highlight_fields=["Region", "mn:Order Date:ok", "region"],
    )
    assert _params(action_workbook)["field-captions"] == "Region,MONTH(Order Date)"


def test_group_and_bin_are_accepted_by_caption(action_workbook: Path) -> None:
    group = _column(action_workbook, "Area", name="[Region (group)]")
    etree.SubElement(
        group, "calculation", {"class": "categorical-bin", "column": "[Region]"}
    )
    bins = _column(
        action_workbook,
        "Amount (bin)",
        datatype="integer",
        type="ordinal",
    )
    etree.SubElement(
        bins, "calculation", {"class": "bin", "formula": "[Amount]", "size": "10"}
    )
    _try_add(action_workbook, highlight_fields=["Area", "Amount (bin)"])
    assert _params(action_workbook)["field-captions"] == "Area,Amount (bin)"


def _add_top_set(path: Path) -> None:
    params = AddSetInput.model_validate(
        {
            "file_path": str(path),
            "set_name": "Top",
            "field_name": "Region",
            "members": ["East"],
        }
    )
    asyncio.run(add_set(params))


@pytest.mark.parametrize(
    ("field", "message"),
    [
        ("Top", "^'Top' is a set; "),
        ("Amount", "^'Amount' is a measure; "),
        ("tmn:Order Date:ok", r"give a date part such as mn:Order Date:ok\.$"),
        ("Order Date", r"give a date part such as mn:Order Date:ok\.$"),
        ("North, South", "^'North, South' has a comma"),
        (
            "Nope",
            "^Field 'Nope' not found in datasource 'federated.sales'. "
            "list_fields shows the names.$",
        ),
    ],
)
def test_wrong_field_is_refused(
    action_workbook: Path, field: str, message: str
) -> None:
    _add_top_set(action_workbook)
    _column(action_workbook, "North, South", name="[NS]")
    before = _snapshot(action_workbook)
    with pytest.raises(ToolFailure, match=message):
        _try_add(action_workbook, highlight_fields=["Region", field])
    assert _snapshot(action_workbook) == before


@pytest.mark.parametrize(
    ("fields", "kind"),
    [
        ({"action_type": "filter"}, "filter"),
        (
            {"action_type": "url", "url": "https://x", "target_worksheets": None},
            "URL",
        ),
    ],
)
def test_highlight_fields_on_other_actions_are_refused(
    action_workbook: Path, fields: dict[str, Any], kind: str
) -> None:
    before = _snapshot(action_workbook)
    with pytest.raises(
        ToolFailure,
        match=f"^highlight_fields is not used by {kind} actions; omit it.$",
    ):
        _try_add(action_workbook, highlight_fields=["Region"], **fields)
    assert _snapshot(action_workbook) == before


def test_field_no_sheet_uses_is_accepted_with_a_note(action_workbook: Path) -> None:
    _column(action_workbook, "Segment")
    reply = _try_add(action_workbook, highlight_fields=["Region", "Segment"])
    assert reply == (
        "Added action 'A'. No source or target sheet uses 'Segment',"
        " so the highlight has no effect there yet."
    ), reply
    assert _params(action_workbook)["field-captions"] == "Region,Segment"


def _add_other_sheet(path: Path, cols: list[str]) -> None:
    """Add sheet 'Other' on a copy of the datasource, as 'federated.other', to Dash."""
    sales = _root(path).find("./datasources/datasource")
    assert sales is not None
    other = copy.deepcopy(sales)
    other.set("name", "federated.other")
    sales.addnext(other)
    params = CreateWorksheetInput.model_validate(
        {
            "file_path": str(path),
            "worksheet_name": "Other",
            "rows": [],
            "columns": cols,
            "data_source_name": "federated.other",
        }
    )
    assert "Created worksheet" in asyncio.run(create_worksheet(params))
    db = _root(path).find("./dashboards/dashboard[@name='Dash']")
    assert db is not None
    zones = db.find("zones")
    assert zones is not None
    _add_zone(zones[0], zones, 0, 0, 100, 100, {"name": "Other"})


def test_target_on_another_datasource_that_uses_the_field_gives_no_note(
    action_workbook: Path,
) -> None:
    _column(action_workbook, "Segment")
    _add_other_sheet(action_workbook, ["Segment"])
    reply = _try_add(
        action_workbook, target_worksheets=["Other"], highlight_fields=["Segment"]
    )
    assert reply == "Added action 'A'.", reply
    assert _params(action_workbook)["field-captions"] == "Segment"


def test_sources_on_different_datasources_are_refused(action_workbook: Path) -> None:
    _add_other_sheet(action_workbook, ["Region"])
    before = _snapshot(action_workbook)
    with pytest.raises(
        ToolFailure,
        match=r"^Worksheets Sheet 1, Other use different datasources"
        r" \(federated.sales, federated.other\); an action's fields must come"
        r" from one.$",
    ):
        _try_add(
            action_workbook,
            source_worksheets=["Sheet 1", "Other"],
            highlight_fields=["Region"],
        )
    assert _snapshot(action_workbook) == before


def test_listing_shows_the_fields_of_a_highlight(action_workbook: Path) -> None:
    _try_add(action_workbook, activation="hover", highlight_fields=["Region"])
    assert _list(action_workbook) == (
        "1 actions\nA: Highlight, On Hover; Sheet 1 → Sheet 2; fields Region"
    )


def test_listing_of_a_filter_with_mappings_is_unchanged(action_workbook: Path) -> None:
    _try_add(action_workbook, action_type="filter", field_mappings={"Region": "Region"})
    line = _list(action_workbook).splitlines()[1]
    assert line == (
        "A: Filter, On Select; Sheet 1 → Sheet 2; fields"
        " [federated.sales].[none:Region:nk] → [federated.sales].[none:Region:nk]"
    )


def _action_lines(path: Path) -> list[str]:
    text = _describe_markdown(_root(path), "sales.twb")
    rest = text.split("\n## Actions\n", 1)[1]
    return rest.split("\n\n", 1)[0].splitlines()


def test_describe_shows_the_fields_of_a_highlight(action_workbook: Path) -> None:
    _try_add(action_workbook, highlight_fields=["Region", "mn:Order Date:ok"])
    assert _action_lines(action_workbook) == [
        "- A: highlight, on select; Sheet 1 → Sheet 2; fields Region, MONTH(Order Date)"
    ]


def test_describe_of_a_filter_with_mappings_is_unchanged(
    action_workbook: Path,
) -> None:
    _try_add(action_workbook, action_type="filter", field_mappings={"Region": "Region"})
    assert _action_lines(action_workbook) == [
        "- A: filter, on select; Sheet 1 → Sheet 2; fields Region → Region"
    ]
