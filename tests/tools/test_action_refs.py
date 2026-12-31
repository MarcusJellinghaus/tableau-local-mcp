"""Renaming and removing a dashboard or worksheet keeps every action reference consistent.

The tools edit a copy of the cached tree, so each test looks the actions up
again after a tool call.
"""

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
    tableau_add_action,
    tableau_list_actions,
)
from tableau_local_mcp.tools.dashboards import (
    CreateDashboardInput,
    ModifyDashboardInput,
    RemoveDashboardInput,
    tableau_create_dashboard,
    tableau_modify_dashboard,
    tableau_remove_dashboard,
)
from tableau_local_mcp.tools.worksheets_manage import (
    ModifyWorksheetInput,
    RemoveWorksheetInput,
    tableau_modify_worksheet,
    tableau_remove_worksheet,
)
from tableau_local_mcp.workbook_io import _check_path
from tableau_local_mcp.xml_order import (
    _ACTIONS_ORDER,
    _WORKBOOK_ORDER,
    _insert_in_order,
)

Errors = Callable[[Path], list[str]]

ACTION_TAGS = pytest.mark.parametrize(
    "tag", ["action", "nav-action", "edit-group-action", "edit-parameter-action"]
)
TARGET_TAGS = pytest.mark.parametrize("tag", ["action", "nav-action"])
HAND = "[Action9_HAND]"


def _root(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


def _insert(
    path: Path,
    tag: str,
    *,
    source: dict[str, str] | None = None,
    target: str | None = None,
    command: str = "tsc:tsl-filter",
    exclude: str | None = None,
) -> None:
    """Insert a hand-written action named ``HAND`` into the workbook's ``<actions>``."""
    root = _root(path)
    actions = root.find("actions")
    if actions is None:
        actions = _insert_in_order(root, "actions", _WORKBOOK_ORDER)
    action = _insert_in_order(actions, tag, _ACTIONS_ORDER)
    action.set("caption", "Hand")
    action.set("name", HAND)
    etree.SubElement(action, "activation", type="on-select")
    if source is not None:
        etree.SubElement(action, "source", {"type": "sheet", **source})
    if target is not None or exclude is not None:
        if tag == "action":
            params = etree.SubElement(action, "command", command=command)
        else:
            params = etree.SubElement(action, "params")
        if exclude is not None:
            etree.SubElement(params, "param", name="exclude", value=exclude)
        if target is not None:
            etree.SubElement(params, "param", name="target", value=target)


def _add(path: Path, **kwargs: Any) -> None:
    fields: dict[str, Any] = {
        "filepath": str(path),
        "dashboard_name": "Dash",
        "action_name": "A",
        "action_type": "filter",
        "source_worksheets": ["Sheet 1"],
        "target_worksheets": ["Sheet 2"],
        **kwargs,
    }
    asyncio.run(tableau_add_action(AddActionInput.model_validate(fields)))


def _rename(path: Path, old: str, new: str) -> str:
    params = ModifyDashboardInput.model_validate(
        {"filepath": str(path), "dashboard_name": old, "new_name": new}
    )
    reply: str = asyncio.run(tableau_modify_dashboard(params))
    assert reply.startswith(f"Modified dashboard '{old}' → '{new}'."), reply
    return reply


def _remove(path: Path, name: str) -> str:
    params = RemoveDashboardInput.model_validate(
        {"filepath": str(path), "dashboard_name": name}
    )
    reply: str = asyncio.run(tableau_remove_dashboard(params))
    assert reply.startswith("Removed dashboard"), reply
    return reply


def _actions(path: Path) -> list[etree._Element]:
    actions = _root(path).find("actions")
    return [] if actions is None else list(actions)


def _hand(path: Path) -> etree._Element:
    found = [a for a in _actions(path) if a.get("name") == HAND]
    assert len(found) == 1
    return found[0]


def _source_dashboard(action: etree._Element) -> str | None:
    source = action.find("source")
    assert source is not None
    return source.get("dashboard")


def _param_values(action: etree._Element) -> list[str | None]:
    return [p.get("value") for p in action.iter("param")]


@ACTION_TAGS
def test_rename_updates_source_dashboard(
    action_workbook: Path, schema_errors: Errors, tag: str
) -> None:
    _insert(action_workbook, tag, source={"dashboard": "Dash"})
    _rename(action_workbook, "Dash", "Board")
    assert _source_dashboard(_hand(action_workbook)) == "Board"
    assert schema_errors(action_workbook) == []


@TARGET_TAGS
def test_rename_updates_target_param(
    action_workbook: Path, schema_errors: Errors, tag: str
) -> None:
    _insert(action_workbook, tag, target="Dash")
    _rename(action_workbook, "Dash", "Board")
    assert _param_values(_hand(action_workbook)) == ["Board"]
    assert schema_errors(action_workbook) == []


def test_rename_updates_tsl_link(action_workbook: Path, schema_errors: Errors) -> None:
    _add(action_workbook, field_mappings={"Region": "Order Date"})
    link = _root(action_workbook).find("actions/action/link")
    assert link is not None
    before = link.get("expression", "")
    assert before.startswith("tsl:Dash?")
    _rename(action_workbook, "Dash", "My Dash")
    link = _root(action_workbook).find("actions/action/link")
    assert link is not None
    assert link.get("expression") == "tsl:My%20Dash?" + before.split("?", 1)[1]
    action = _root(action_workbook).find("actions/action")
    assert action is not None
    assert _source_dashboard(action) == "My Dash"
    assert _param_values(action)[-1] == "My Dash"
    assert schema_errors(action_workbook) == []


def test_rename_counts_changed_actions(action_workbook: Path) -> None:
    _add(action_workbook, field_mappings={"Region": "Order Date"})
    reply = _rename(action_workbook, "Dash", "Board")
    # source, target param and link change in one action
    assert "1 action." in reply


def test_rename_to_new_keeps_navigate_target(action_workbook: Path) -> None:
    _insert(
        action_workbook,
        "action",
        source={"dashboard": "Dash"},
        target="new",
        command="tsc:tsl-navigate",
    )
    _rename(action_workbook, "Dash", "new")
    action = _hand(action_workbook)
    assert _param_values(action) == ["new"]
    assert _source_dashboard(action) == "new"


def test_rename_from_new_keeps_navigate_target(action_workbook: Path) -> None:
    _rename(action_workbook, "Dash", "new")
    _insert(
        action_workbook,
        "action",
        source={"dashboard": "new"},
        target="new",
        command="tsc:tsl-navigate",
    )
    _rename(action_workbook, "new", "Board")
    action = _hand(action_workbook)
    assert _param_values(action) == ["new"]
    assert _source_dashboard(action) == "Board"


@ACTION_TAGS
def test_remove_drops_action_with_dashboard_source(
    action_workbook: Path, schema_errors: Errors, tag: str
) -> None:
    _insert(action_workbook, tag, source={"dashboard": "Dash"})
    reply = _remove(action_workbook, "Dash")
    assert _actions(action_workbook) == []
    assert "1 action" in reply
    assert schema_errors(action_workbook) == []


@TARGET_TAGS
def test_remove_drops_action_with_only_target_param(
    action_workbook: Path, schema_errors: Errors, tag: str
) -> None:
    _insert(action_workbook, tag, target="Dash")
    reply = _remove(action_workbook, "Dash")
    assert _actions(action_workbook) == []
    assert "1 action" in reply
    assert schema_errors(action_workbook) == []


def test_remove_counts_all_removed_actions(action_workbook: Path) -> None:
    _add(action_workbook, action_name="A")
    _add(action_workbook, action_name="B", field_mappings={"Region": "Order Date"})
    _insert(action_workbook, "nav-action", target="Dash")
    reply = _remove(action_workbook, "Dash")
    assert _actions(action_workbook) == []
    assert "3 actions" in reply


def test_remove_without_actions_reports_none(action_workbook: Path) -> None:
    reply = _remove(action_workbook, "Dash")
    assert "action" not in reply


def test_remove_new_keeps_navigate_action(
    action_workbook: Path, schema_errors: Errors
) -> None:
    _rename(action_workbook, "Dash", "new")
    _insert(
        action_workbook,
        "action",
        source={"worksheet": "Sheet 4"},
        target="new",
        command="tsc:tsl-navigate",
    )
    reply = _remove(action_workbook, "new")
    assert _param_values(_hand(action_workbook)) == ["new"]
    assert "action" not in reply
    assert schema_errors(action_workbook) == []


def _datasource_action(path: Path) -> etree._Element | None:
    return _root(path).find("datasources/datasource/actions/action")


def test_datasource_actions_are_untouched(action_workbook: Path) -> None:
    datasource = _root(action_workbook).find("datasources/datasource")
    assert datasource is not None
    ds_actions = etree.SubElement(datasource, "actions")
    ds_action = etree.SubElement(ds_actions, "action", name="[Action1_DS]")
    etree.SubElement(ds_action, "source", dashboard="Dash", type="sheet")
    command = etree.SubElement(ds_action, "command", command="tsc:tsl-filter")
    etree.SubElement(command, "param", name="target", value="Dash")

    _rename(action_workbook, "Dash", "Board")
    renamed = _datasource_action(action_workbook)
    assert renamed is not None
    assert _source_dashboard(renamed) == "Dash"
    assert _param_values(renamed) == ["Dash"]

    _rename(action_workbook, "Board", "Dash")
    reply = _remove(action_workbook, "Dash")
    assert _datasource_action(action_workbook) is not None
    assert "action" not in reply


def _rename_ws(path: Path, old: str, new: str) -> str:
    params = ModifyWorksheetInput.model_validate(
        {"filepath": str(path), "worksheet_name": old, "new_name": new}
    )
    reply: str = asyncio.run(tableau_modify_worksheet(params))
    return reply


def _remove_ws(path: Path, name: str) -> str:
    params = RemoveWorksheetInput.model_validate(
        {"filepath": str(path), "worksheet_name": name}
    )
    reply: str = asyncio.run(tableau_remove_worksheet(params))
    assert reply.startswith("Removed worksheet"), reply
    return reply


def _source(action: etree._Element) -> etree._Element:
    source = action.find("source")
    assert source is not None
    return source


def _exclude(action: etree._Element) -> str | None:
    found = [p for p in action.iter("param") if p.get("name") == "exclude"]
    return found[0].get("value") if found else None


@ACTION_TAGS
def test_rename_ws_updates_source_worksheet(
    action_workbook: Path, schema_errors: Errors, tag: str
) -> None:
    _insert(action_workbook, tag, source={"dashboard": "Dash", "worksheet": "Sheet 1"})
    assert _rename_ws(action_workbook, "Sheet 1", "First").startswith(
        "Modified worksheet 'Sheet 1' → 'First'."
    )
    assert _source(_hand(action_workbook)).get("worksheet") == "First"
    assert schema_errors(action_workbook) == []


def test_rename_ws_updates_exclude_sheet_and_exclude(
    action_workbook: Path, schema_errors: Errors
) -> None:
    _add(action_workbook, source_worksheets=["Sheet 1", "Sheet 2"])
    _rename_ws(action_workbook, "Sheet 3", "Third")
    action = _actions(action_workbook)[0]
    assert [e.get("name") for e in _source(action)] == ["Third"]
    assert _exclude(action) == "Sheet 1,Third"
    assert schema_errors(action_workbook) == []


def test_rename_ws_listing_shows_new_source(action_workbook: Path) -> None:
    _add(action_workbook)
    _rename_ws(action_workbook, "Sheet 1", "First")
    params = ListActionsInput.model_validate({"filepath": str(action_workbook)})
    reply = asyncio.run(tableau_list_actions(params))
    assert "; First → Sheet 2" in reply.splitlines()[1], reply


@TARGET_TAGS
def test_rename_ws_updates_target_param(
    action_workbook: Path, schema_errors: Errors, tag: str
) -> None:
    _insert(action_workbook, tag, source={"worksheet": "Sheet 1"}, target="Sheet 4")
    _rename_ws(action_workbook, "Sheet 4", "Fourth")
    assert _param_values(_hand(action_workbook)) == ["Fourth"]
    assert schema_errors(action_workbook) == []


@pytest.mark.parametrize(
    "tag", ["nav-action", "edit-group-action", "edit-parameter-action"]
)
def test_rename_ws_updates_exclude_in_params(action_workbook: Path, tag: str) -> None:
    _insert(
        action_workbook, tag, source={"worksheet": "Sheet 1"}, exclude="Sheet 3,Sheet 4"
    )
    _rename_ws(action_workbook, "Sheet 4", "Fourth")
    assert _exclude(_hand(action_workbook)) == "Sheet 3,Fourth"


def test_rename_ws_to_comma_name_in_exclude_fails(action_workbook: Path) -> None:
    _add(action_workbook)
    before = etree.tostring(_root(action_workbook))
    with pytest.raises(ToolFailure, match="^Worksheet name 'A,B' has a comma"):
        _rename_ws(action_workbook, "Sheet 3", "A,B")
    assert etree.tostring(_root(action_workbook)) == before
    assert _rename_ws(action_workbook, "Sheet 4", "A,B").startswith(
        "Modified worksheet 'Sheet 4' → 'A,B'."
    )


def test_rename_unknown_ws_is_error(action_workbook: Path) -> None:
    with pytest.raises(ToolFailure, match="^Worksheet 'Nope' not found."):
        _rename_ws(action_workbook, "Nope", "Other")


def test_rename_ws_new_keeps_navigate_target(action_workbook: Path) -> None:
    _rename_ws(action_workbook, "Sheet 4", "new")
    _insert(
        action_workbook,
        "action",
        source={"worksheet": "Sheet 1"},
        target="new",
        command="tsc:tsl-navigate",
    )
    _rename_ws(action_workbook, "new", "Board")
    assert _param_values(_hand(action_workbook)) == ["new"]


@ACTION_TAGS
def test_remove_ws_drops_action_with_that_source(
    action_workbook: Path, schema_errors: Errors, tag: str
) -> None:
    _insert(action_workbook, tag, source={"worksheet": "Sheet 4"})
    reply = _remove_ws(action_workbook, "Sheet 4")
    assert _actions(action_workbook) == []
    assert "1 action" in reply
    assert schema_errors(action_workbook) == []


@TARGET_TAGS
def test_remove_ws_drops_action_with_that_target(
    action_workbook: Path, schema_errors: Errors, tag: str
) -> None:
    _insert(action_workbook, tag, source={"worksheet": "Sheet 1"}, target="Sheet 4")
    reply = _remove_ws(action_workbook, "Sheet 4")
    assert _actions(action_workbook) == []
    assert "1 action" in reply
    assert schema_errors(action_workbook) == []


def test_remove_ws_drops_exclude_refs_of_surviving_action(
    action_workbook: Path, schema_errors: Errors
) -> None:
    _add(action_workbook, source_worksheets=["Sheet 1", "Sheet 2"])
    reply = _remove_ws(action_workbook, "Sheet 3")
    action = _actions(action_workbook)[0]
    assert list(_source(action)) == []
    assert _exclude(action) == "Sheet 1"
    assert "action" not in reply
    assert schema_errors(action_workbook) == []


@pytest.mark.parametrize(
    "tag", ["nav-action", "edit-group-action", "edit-parameter-action"]
)
def test_remove_ws_drops_exclude_item_in_params(
    action_workbook: Path, tag: str
) -> None:
    _insert(
        action_workbook, tag, source={"worksheet": "Sheet 1"}, exclude="Sheet 3,Sheet 4"
    )
    _remove_ws(action_workbook, "Sheet 4")
    assert _exclude(_hand(action_workbook)) == "Sheet 3"
    _remove_ws(action_workbook, "Sheet 3")
    assert _exclude(_hand(action_workbook)) is None


def test_remove_ws_drops_dashboard_source_with_rest_excluded(
    action_workbook: Path,
) -> None:
    _insert(action_workbook, "action", source={"dashboard": "Dash"}, target="Sheet 4")
    source = _source(_hand(action_workbook))
    for name in ("Sheet 2", "Sheet 3"):
        etree.SubElement(source, "exclude-sheet", name=name)
    reply = _remove_ws(action_workbook, "Sheet 1")
    assert _actions(action_workbook) == []
    assert "1 action" in reply


def test_remove_ws_drops_action_whose_exclude_covers_rest(
    action_workbook: Path,
) -> None:
    _add(action_workbook, source_worksheets=["Sheet 1"], target_worksheets=["Sheet 2"])
    reply = _remove_ws(action_workbook, "Sheet 2")
    assert _actions(action_workbook) == []
    assert "1 action" in reply


def test_remove_ws_counts_all_removed_and_keeps_url(
    action_workbook: Path, schema_errors: Errors
) -> None:
    _add(action_workbook)
    _add(
        action_workbook,
        action_name="U",
        action_type="url",
        url="https://example.com",
        source_worksheets=["Sheet 2"],
        target_worksheets=None,
    )
    _insert(
        action_workbook, "nav-action", source={"worksheet": "Sheet 2"}, target="Sheet 1"
    )
    reply = _remove_ws(action_workbook, "Sheet 1")
    assert [a.get("caption") for a in _actions(action_workbook)] == ["U"]
    assert "2 actions" in reply
    assert schema_errors(action_workbook) == []


def test_remove_unrelated_ws_keeps_nav_to_empty_dashboard(
    action_workbook: Path,
) -> None:
    dashboards = _root(action_workbook).find("dashboards")
    assert dashboards is not None
    etree.SubElement(dashboards, "dashboard", name="Empty")
    _insert(
        action_workbook, "nav-action", source={"worksheet": "Sheet 1"}, target="Empty"
    )
    reply = _remove_ws(action_workbook, "Sheet 4")
    assert _param_values(_hand(action_workbook)) == ["Empty"]
    assert "action" not in reply


def test_remove_last_sheet_of_dashboard_keeps_nav_to_it(
    action_workbook: Path,
) -> None:
    params = CreateDashboardInput.model_validate(
        {
            "filepath": str(action_workbook),
            "dashboard_name": "D2",
            "worksheets": [{"worksheet_name": "Sheet 4"}],
        }
    )
    asyncio.run(tableau_create_dashboard(params))
    _insert(action_workbook, "nav-action", source={"worksheet": "Sheet 1"}, target="D2")
    reply = _remove_ws(action_workbook, "Sheet 4")
    assert _param_values(_hand(action_workbook)) == ["D2"]
    assert "action" not in reply
