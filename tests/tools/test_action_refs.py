"""Renaming and removing a dashboard keeps every action reference consistent.

The tools edit a copy of the cached tree, so each test looks the actions up
again after a tool call.
"""

import asyncio
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree

from tableau_local_mcp import state
from tableau_local_mcp.tools.actions import AddActionInput, tableau_add_action
from tableau_local_mcp.tools.dashboards import (
    RemoveDashboardInput,
    RenameDashboardInput,
    tableau_remove_dashboard,
    tableau_rename_dashboard,
)
from tableau_local_mcp.workbook_io import _check_path
from tableau_local_mcp.xml_helpers import (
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
    if target is not None:
        if tag == "action":
            params = etree.SubElement(action, "command", command=command)
        else:
            params = etree.SubElement(action, "params")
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
    reply = asyncio.run(tableau_add_action(AddActionInput.model_validate(fields)))
    assert reply.startswith("Successfully"), reply


def _rename(path: Path, old: str, new: str) -> str:
    params = RenameDashboardInput.model_validate(
        {"filepath": str(path), "old_name": old, "new_name": new}
    )
    reply: str = asyncio.run(tableau_rename_dashboard(params))
    assert reply.startswith("✅"), reply
    return reply


def _remove(path: Path, name: str) -> str:
    params = RemoveDashboardInput.model_validate(
        {"filepath": str(path), "dashboard_name": name}
    )
    reply: str = asyncio.run(tableau_remove_dashboard(params))
    assert reply.startswith("✅"), reply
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


def test_rename_counts_action_references(action_workbook: Path) -> None:
    _add(action_workbook, field_mappings={"Region": "Order Date"})
    reply = _rename(action_workbook, "Dash", "Board")
    # dashboard, window, source, target param, link
    assert "**Updated 5 references.**" in reply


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
    assert "**Removed 1 action(s).**" in reply
    assert schema_errors(action_workbook) == []


@TARGET_TAGS
def test_remove_drops_action_with_only_target_param(
    action_workbook: Path, schema_errors: Errors, tag: str
) -> None:
    _insert(action_workbook, tag, target="Dash")
    reply = _remove(action_workbook, "Dash")
    assert _actions(action_workbook) == []
    assert "**Removed 1 action(s).**" in reply
    assert schema_errors(action_workbook) == []


def test_remove_counts_all_removed_actions(action_workbook: Path) -> None:
    _add(action_workbook, action_name="A")
    _add(action_workbook, action_name="B", field_mappings={"Region": "Order Date"})
    _insert(action_workbook, "nav-action", target="Dash")
    reply = _remove(action_workbook, "Dash")
    assert _actions(action_workbook) == []
    assert "**Removed 3 action(s).**" in reply


def test_remove_without_actions_reports_none(action_workbook: Path) -> None:
    reply = _remove(action_workbook, "Dash")
    assert "action(s)" not in reply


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
    assert "action(s)" not in reply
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
    assert "action(s)" not in reply
