"""The go-to-sheet action: creating, listing, removing and following its target."""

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
from tableau_local_mcp.tools.dashboards import (
    CreateDashboardInput,
    ModifyDashboardInput,
    RemoveDashboardInput,
    create_dashboard,
    modify_dashboard,
    remove_dashboard,
)
from tableau_local_mcp.tools.worksheets_manage import (
    ModifyWorksheetInput,
    RemoveWorksheetInput,
    modify_worksheet,
    remove_worksheet,
)
from tableau_local_mcp.workbook_io import _check_path
from tableau_local_mcp.xml_order import _manifest_has

Errors = Callable[[Path], list[str]]
Run = Callable[..., str]

# Target name -> what it is; all three are added by the book fixture
TARGETS = ["Sheet 4", "Detail Board", "Tale"]


def _root(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


@pytest.fixture
def book(action_workbook: Path, run_tool: Run) -> Path:
    """The action workbook with a second dashboard and a story."""
    run_tool(
        create_dashboard,
        CreateDashboardInput,
        file_path=str(action_workbook),
        dashboard_name="Detail Board",
        worksheets=[{"worksheet_name": "Sheet 4"}],
    )
    dashboards = _root(action_workbook).find("dashboards")
    assert dashboards is not None
    etree.SubElement(dashboards, "dashboard", name="Tale", type="storyboard")
    return action_workbook


def _add(path: Path, **kwargs: Any) -> str:
    fields: dict[str, Any] = {
        "file_path": str(path),
        "dashboard_name": "Dash",
        "action_name": "Go",
        "action_type": "go-to-sheet",
        "source_worksheets": ["Sheet 1"],
        "target_sheet_name": "Sheet 4",
        **kwargs,
    }
    reply: str = asyncio.run(add_action(AddActionInput.model_validate(fields)))
    return reply


def _list(path: Path) -> str:
    params = ListActionsInput.model_validate({"file_path": str(path)})
    reply: str = asyncio.run(list_actions(params))
    return reply


def _nav(path: Path) -> list[etree._Element]:
    return _root(path).findall("actions/nav-action")


def _target(path: Path) -> str | None:
    param = _root(path).find("actions/nav-action/params/param[@name='sheet']")
    assert param is not None
    return param.get("value")


@pytest.mark.parametrize("target", TARGETS)
@pytest.mark.parametrize(
    ("activation", "written", "shown"),
    [
        ("select", "on-select", "On Select"),
        ("hover", "on-hover", "On Hover"),
        ("menu", None, "On Menu"),
    ],
)
def test_create_and_list(
    book: Path,
    schema_errors: Errors,
    target: str,
    activation: str,
    written: str | None,
    shown: str,
) -> None:
    # The hand-made story has no zones, which the schema refuses
    before = schema_errors(book)
    assert _add(book, target_sheet_name=target, activation=activation) == (
        "Added action 'Go'."
    )
    (action,) = _nav(book)
    found = action.find("activation")
    if written is None:
        assert found is None
    else:
        assert found is not None
        assert dict(found.items()) == {"type": written}
    source = action.find("source")
    assert source is not None
    assert dict(source.items()) == {
        "dashboard": "Dash",
        "type": "sheet",
        "worksheet": "Sheet 1",
    }
    assert _target(book) == target
    assert _manifest_has(_root(book), "NavigationAction")
    assert len(schema_errors(book)) == len(before)
    assert _list(book) == f"1 actions\nGo: Go to Sheet, {shown}; Sheet 1 → {target}"


def test_names_are_matched_in_any_case(book: Path) -> None:
    _add(
        book,
        dashboard_name="dash",
        source_worksheets=["sheet 1"],
        target_sheet_name="detail board",
    )
    assert _target(book) == "Detail Board"


def test_remove(book: Path, run_tool: Run) -> None:
    _add(book)
    reply = run_tool(
        remove_action, RemoveActionInput, file_path=str(book), action_name="go"
    )
    assert reply == "Removed action 'Go'."
    assert _nav(book) == []


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"target_sheet_name": None}, "target_sheet_name is required"),
        ({"target_sheet_name": " "}, "target_sheet_name is required"),
        ({"target_worksheets": ["Sheet 2"]}, "target_worksheets is not used"),
        ({"field_mappings": {"Region": "Region"}}, "field_mappings is not used"),
        ({"url": "https://example.com"}, "url is not used"),
        ({"highlight_fields": ["Region"]}, "highlight_fields is not used"),
        ({"target_sheet_name": "Nope"}, "Target sheet 'Nope' not found. Available:"),
        ({"target_sheet_name": "dash"}, "Target sheet 'Dash' is the dashboard"),
        ({"source_worksheets": ["Sheet 4"]}, "is not on dashboard"),
        (
            {"action_type": "filter", "target_worksheets": ["Sheet 2"]},
            "target_sheet_name is not used by filter actions",
        ),
        (
            {"action_type": "url", "url": "https://example.com"},
            "target_sheet_name is not used by URL actions",
        ),
    ],
)
def test_refused_inputs(book: Path, kwargs: dict[str, Any], message: str) -> None:
    before = etree.tostring(_root(book))
    with pytest.raises(ToolFailure, match=message):
        _add(book, **kwargs)
    assert etree.tostring(_root(book)) == before


@pytest.mark.parametrize(
    ("tool", "model", "inputs", "target", "new"),
    [
        (
            modify_worksheet,
            ModifyWorksheetInput,
            {"worksheet_name": "Sheet 4"},
            "Sheet 4",
            "Details",
        ),
        (
            modify_dashboard,
            ModifyDashboardInput,
            {"dashboard_name": "Detail Board"},
            "Detail Board",
            "Board",
        ),
    ],
)
def test_renaming_the_target_updates_the_action(
    book: Path,
    run_tool: Run,
    tool: Any,
    model: Any,
    inputs: dict[str, str],
    target: str,
    new: str,
) -> None:
    _add(book, target_sheet_name=target)
    run_tool(tool, model, file_path=str(book), new_name=new, **inputs)
    assert _target(book) == new


@pytest.mark.parametrize(
    ("tool", "model", "inputs", "target"),
    [
        (
            remove_worksheet,
            RemoveWorksheetInput,
            {"worksheet_name": "Sheet 4"},
            "Sheet 4",
        ),
        (
            remove_dashboard,
            RemoveDashboardInput,
            {"dashboard_name": "Detail Board"},
            "Detail Board",
        ),
    ],
)
def test_removing_the_target_removes_the_action(
    book: Path,
    run_tool: Run,
    tool: Any,
    model: Any,
    inputs: dict[str, str],
    target: str,
) -> None:
    _add(book, target_sheet_name=target)
    reply = run_tool(tool, model, file_path=str(book), **inputs)
    assert "1 action" in reply, reply
    assert _nav(book) == []


def test_number_is_unique_across_action_kinds(book: Path) -> None:
    _add(book, action_name="One")
    _add(
        book,
        action_name="Two",
        action_type="filter",
        target_sheet_name=None,
        target_worksheets=["Sheet 2"],
    )
    _add(book, action_name="Three")
    actions = _root(book).find("actions")
    assert actions is not None
    numbers = {a.get("caption"): a.get("name", "").split("_")[0] for a in actions}
    assert numbers == {"One": "[Action1", "Two": "[Action2", "Three": "[Action3"}
    assert [a.tag for a in actions] == ["action", "nav-action", "nav-action"]
