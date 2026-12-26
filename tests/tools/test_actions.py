"""Adding, removing and listing actions: schema-valid XML, checked inputs, readable listings."""

import asyncio
import copy
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree

from tableau_local_mcp import state
from tableau_local_mcp.action_describe import _action_info
from tableau_local_mcp.dashboard_xml import _add_zone
from tableau_local_mcp.tools.actions import (
    AddActionInput,
    ListActionsInput,
    RemoveActionInput,
    tableau_add_action,
    tableau_list_actions,
    tableau_remove_action,
)
from tableau_local_mcp.tools.analysis_visuals import (
    AnalyzeVisualsInput,
    tableau_analyze_visuals,
)
from tableau_local_mcp.tools.dashboards import (
    CreateDashboardInput,
    tableau_create_dashboard,
)
from tableau_local_mcp.tools.worksheets_create import (
    CreateWorksheetInput,
    tableau_create_worksheet,
)
from tableau_local_mcp.workbook_io import _check_path


@pytest.fixture
def workbook(sheet_workbook: Callable[..., Path]) -> Path:
    """Sheet 1 placed on dashboard "Dash"."""
    path = sheet_workbook(["Amount"], ["Region"])
    params = CreateDashboardInput.model_validate(
        {
            "filepath": str(path),
            "dashboard_name": "Dash",
            "worksheets": [{"worksheet_name": "Sheet 1"}],
        }
    )
    reply = asyncio.run(tableau_create_dashboard(params))
    assert not reply.startswith("Error")
    return path


def _add(path: Path, name: str, action_type: str, **kwargs: Any) -> None:
    fields: dict[str, Any] = {
        "filepath": str(path),
        "dashboard_name": "Dash",
        "action_name": name,
        "action_type": action_type,
        "source_worksheets": ["Sheet 1"],
        **kwargs,
    }
    if action_type != "url":
        fields.setdefault("target_worksheets", ["Sheet 1"])
    reply = asyncio.run(tableau_add_action(AddActionInput.model_validate(fields)))
    assert reply.startswith("Successfully"), reply


def _list(path: Path) -> str:
    params = ListActionsInput.model_validate({"filepath": str(path)})
    reply: str = asyncio.run(tableau_list_actions(params))
    return reply


def test_filter_action(workbook: Path) -> None:
    _add(workbook, "F", "filter")
    reply = _list(workbook)
    assert "**Type:** Filter" in reply
    assert "**Activation:** On Select" in reply
    assert "tsc:" not in reply
    assert "**URL:**" not in reply


def test_highlight_action_on_hover(workbook: Path) -> None:
    _add(workbook, "H", "highlight", activation="on-hover")
    reply = _list(workbook)
    assert "**Type:** Highlight" in reply
    assert "**Activation:** On Hover" in reply
    assert "tsc:" not in reply


def test_url_action(workbook: Path) -> None:
    _add(workbook, "U", "url", url="https://example.com")
    reply = _list(workbook)
    assert "**Type:** URL" in reply
    assert "**URL:** `https://example.com`" in reply
    assert "tsc:" not in reply


def test_analyze_visuals_shows_type_and_url(workbook: Path) -> None:
    _add(workbook, "F", "filter")
    _add(workbook, "U", "url", url="https://example.com")
    params = AnalyzeVisualsInput.model_validate({"filepath": str(workbook)})
    reply = asyncio.run(tableau_analyze_visuals(params))
    assert "**F** (type: filter)" in reply
    assert "**U** (type: url)" in reply
    assert "URL: `https://example.com`" in reply
    assert "tsc:" not in reply


Errors = Callable[[Path], list[str]]


def _root(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


def _snapshot(path: Path) -> bytes:
    return etree.tostring(state.context.workbooks[_check_path(str(path))])


def _try_add(path: Path, **kwargs: Any) -> str:
    fields: dict[str, Any] = {
        "filepath": str(path),
        "dashboard_name": "Dash",
        "action_name": "A",
        "action_type": "filter",
        "source_worksheets": ["Sheet 1"],
        "target_worksheets": ["Sheet 2"],
        **kwargs,
    }
    reply: str = asyncio.run(tableau_add_action(AddActionInput.model_validate(fields)))
    return reply


def _added(path: Path, **kwargs: Any) -> etree._Element:
    """Add an action and return its element from the cached tree."""
    reply = _try_add(path, **kwargs)
    assert reply.startswith("Successfully"), reply
    caption = kwargs.get("action_name", "A")
    action = _root(path).find(f"./actions/action[@caption='{caption}']")
    assert action is not None
    return action


def _params(action: etree._Element) -> dict[str, str]:
    return {
        p.get("name", ""): p.get("value", "") for p in action.findall("command/param")
    }


def test_new_actions_element_comes_before_worksheets(
    action_workbook: Path, schema_errors: Errors
) -> None:
    assert _root(action_workbook).find("actions") is None
    _added(action_workbook)
    tags = [child.tag for child in _root(action_workbook)]
    assert tags.index("actions") < tags.index("worksheets")
    assert schema_errors(action_workbook) == []


def test_new_action_comes_before_nav_action(
    action_workbook: Path, schema_errors: Errors
) -> None:
    _added(action_workbook, action_name="First")
    actions = _root(action_workbook).find("actions")
    assert actions is not None
    etree.SubElement(actions, "nav-action", caption="Go", name="[Action9_NAV]")
    _added(action_workbook, action_name="Second")
    actions = _root(action_workbook).find("actions")
    assert actions is not None
    assert [(c.tag, c.get("caption")) for c in actions] == [
        ("action", "First"),
        ("action", "Second"),
        ("nav-action", "Go"),
    ]
    assert schema_errors(action_workbook) == []


def test_filter_with_two_sources_has_one_source_with_exclude_sheet(
    action_workbook: Path, schema_errors: Errors
) -> None:
    action = _added(
        action_workbook,
        source_worksheets=["Sheet 1", "Sheet 2"],
        target_worksheets=["Sheet 1", "Sheet 2", "Sheet 3"],
    )
    sources = action.findall("source")
    assert len(sources) == 1
    assert sources[0].get("worksheet") is None
    assert sources[0].get("dashboard") == "Dash"
    assert [e.get("name") for e in sources[0]] == ["Sheet 3"]
    assert action.find("command[@command='tsc:tsl-filter']") is not None
    assert "exclude" not in _params(action)
    assert schema_errors(action_workbook) == []


def test_highlight_with_several_sources(
    action_workbook: Path, schema_errors: Errors
) -> None:
    action = _added(
        action_workbook,
        action_type="highlight",
        source_worksheets=["Sheet 1", "Sheet 2"],
        target_worksheets=["Sheet 3"],
    )
    sources = action.findall("source")
    assert len(sources) == 1
    assert sources[0].get("worksheet") is None
    assert [e.get("name") for e in sources[0]] == ["Sheet 3"]
    assert action.find("command[@command='tsc:brush']") is not None
    assert _params(action) == {
        "exclude": "Sheet 1,Sheet 2",
        "special-fields": "all",
        "target": "Dash",
    }
    assert schema_errors(action_workbook) == []


def test_on_menu_is_written_as_explicit(
    action_workbook: Path, schema_errors: Errors
) -> None:
    reply = _try_add(action_workbook, activation="on-menu")
    assert "**Activation:** on-menu" in reply
    activation = _root(action_workbook).find("./actions/action/activation")
    assert activation is not None
    assert activation.get("type") == "explicit"
    assert schema_errors(action_workbook) == []


def test_source_that_is_not_a_target_is_excluded(
    action_workbook: Path, schema_errors: Errors
) -> None:
    action = _added(action_workbook)
    source = action.find("source")
    assert source is not None
    assert source.get("worksheet") == "Sheet 1"
    assert _params(action) == {
        "exclude": "Sheet 1,Sheet 3",
        "special-fields": "all",
        "target": "Dash",
    }
    assert schema_errors(action_workbook) == []


def test_filter_card_and_container_zones_are_not_excluded(
    action_workbook: Path, schema_errors: Errors
) -> None:
    db = _root(action_workbook).find("./dashboards/dashboard[@name='Dash']")
    assert db is not None
    zones = db.find("zones")
    assert zones is not None
    top = zones[0]
    _add_zone(
        top,
        zones,
        0,
        0,
        100,
        100,
        {
            "name": "Sheet 4",
            "type-v2": "filter",
            "param": "[federated.sales].[none:Region:nk]",
        },
    )
    _add_zone(top, zones, 0, 0, 100, 100, {"name": "Sheet 4", "type-v2": "layout-flow"})
    action = _added(action_workbook, target_worksheets=["Sheet 1", "Sheet 2"])
    assert _params(action)["exclude"] == "Sheet 3"
    assert schema_errors(action_workbook) == []


@pytest.mark.parametrize(
    "fields",
    [
        {"source_worksheets": ["Sheet 4"]},
        {"target_worksheets": ["Sheet 4"]},
        {"action_type": "highlight", "source_worksheets": ["Sheet 4"]},
        {
            "action_type": "url",
            "url": "https://x",
            "target_worksheets": None,
            "source_worksheets": ["Sheet 4"],
        },
    ],
)
def test_sheet_not_on_dashboard_is_an_error(
    action_workbook: Path, fields: dict[str, Any]
) -> None:
    before = _snapshot(action_workbook)
    reply = _try_add(action_workbook, **fields)
    assert reply.startswith("Error: "), reply
    assert "is not on dashboard 'Dash'" in reply
    assert _snapshot(action_workbook) == before


@pytest.mark.parametrize(
    "fields",
    [
        {"url": "https://x"},
        {"action_type": "highlight", "url": "https://x"},
        {"action_type": "highlight", "field_mappings": {"Region": "Region"}},
        {"action_type": "url", "url": "https://x"},
        {
            "action_type": "url",
            "url": "https://x",
            "target_worksheets": None,
            "field_mappings": {"Region": "Region"},
        },
    ],
)
def test_unused_input_is_an_error(
    action_workbook: Path, fields: dict[str, Any]
) -> None:
    before = _snapshot(action_workbook)
    reply = _try_add(action_workbook, **fields)
    assert reply.startswith("Error"), reply
    assert _snapshot(action_workbook) == before


@pytest.mark.parametrize(
    "fields",
    [
        {"url": ""},
        {"action_type": "highlight", "field_mappings": {}},
        {"action_type": "url", "url": "https://x", "target_worksheets": []},
        {
            "action_type": "url",
            "url": "https://x",
            "target_worksheets": None,
            "field_mappings": {},
        },
    ],
)
def test_empty_unused_input_is_no_error(
    action_workbook: Path, schema_errors: Errors, fields: dict[str, Any]
) -> None:
    reply = _try_add(action_workbook, **fields)
    assert reply.startswith("Successfully"), reply
    assert schema_errors(action_workbook) == []


def test_url_action_with_field_mappings_changes_nothing(action_workbook: Path) -> None:
    before = _snapshot(action_workbook)
    reply = _try_add(
        action_workbook,
        action_type="url",
        url="https://example.com",
        target_worksheets=None,
        field_mappings={"Region": "Region"},
    )
    assert reply.startswith("Error"), reply
    assert _snapshot(action_workbook) == before


def test_url_action_is_a_link_without_command(
    action_workbook: Path, schema_errors: Errors
) -> None:
    action = _added(
        action_workbook,
        action_name="Open",
        action_type="url",
        url="https://example.com/<Category>",
        target_worksheets=None,
    )
    assert action.find("command") is None
    links = action.findall("link")
    assert len(links) == 1
    assert links[0].get("caption") == "Open"
    assert links[0].get("expression") == "https://example.com/<Category>"
    assert links[0].get("url-action-type") is None
    assert schema_errors(action_workbook) == []


def test_url_action_with_several_sources_has_one_source_with_exclude_sheet(
    action_workbook: Path, schema_errors: Errors
) -> None:
    action = _added(
        action_workbook,
        action_type="url",
        url="https://example.com",
        source_worksheets=["Sheet 1", "Sheet 2"],
        target_worksheets=None,
    )
    sources = action.findall("source")
    assert len(sources) == 1
    assert sources[0].get("worksheet") is None
    assert sources[0].get("dashboard") == "Dash"
    assert [e.get("name") for e in sources[0]] == ["Sheet 3"]
    assert schema_errors(action_workbook) == []


def test_list_actions_reads_old_url_command(action_workbook: Path) -> None:
    root = _root(action_workbook)
    actions = etree.SubElement(root, "actions")
    action = etree.SubElement(actions, "action", caption="Old", name="[Action1_OLD]")
    etree.SubElement(action, "activation", type="on-select")
    command = etree.SubElement(action, "command", command="tsc:tsl-navigate")
    etree.SubElement(command, "param", name="url", value="https://old.example.com")
    etree.SubElement(command, "param", name="target", value="new")
    reply = _list(action_workbook)
    assert "**Type:** URL" in reply
    assert "**URL:** `https://old.example.com`" in reply


def test_action_info_of_filter_with_mapping_link() -> None:
    action = etree.Element("action")
    etree.SubElement(action, "link", expression="tsl:Dash?Sheet%202~s0=<[x]~na>")
    etree.SubElement(action, "command", command="tsc:tsl-filter")
    assert _action_info(action) == ("filter", "")
    del action[1]
    assert _action_info(action) == ("filter", "")


def test_action_info_of_url_link() -> None:
    action = etree.Element("action")
    etree.SubElement(action, "link", expression="https://example.com")
    assert _action_info(action) == ("url", "https://example.com")


def test_duplicate_sources_give_single_sheet_form(
    action_workbook: Path, schema_errors: Errors
) -> None:
    action = _added(action_workbook, source_worksheets=["Sheet 1", "sheet 1"])
    sources = action.findall("source")
    assert len(sources) == 1
    assert sources[0].get("worksheet") == "Sheet 1"
    assert len(sources[0]) == 0
    assert schema_errors(action_workbook) == []


def test_comma_in_excluded_sheet_name_is_an_error(action_workbook: Path) -> None:
    root = _root(action_workbook)
    for elem in root.iter("worksheet", "zone"):
        if elem.get("name") == "Sheet 3":
            elem.set("name", "Sheet, 3")
    before = _snapshot(action_workbook)
    reply = _try_add(action_workbook)
    assert reply.startswith("Error: "), reply
    assert "Sheet, 3" in reply
    assert _snapshot(action_workbook) == before


@pytest.mark.parametrize(
    "fields",
    [
        {"dashboard_name": "Nope"},
        {"source_worksheets": ["Nope"]},
        {"target_worksheets": ["Nope"]},
        {"target_worksheets": None},
        {"target_worksheets": []},
        {"action_type": "highlight", "target_worksheets": None},
    ],
)
def test_bad_input_reply_starts_with_error(
    action_workbook: Path, fields: dict[str, Any]
) -> None:
    reply = _try_add(action_workbook, **fields)
    assert reply.startswith("Error"), reply


def test_duplicate_action_name_is_an_error(action_workbook: Path) -> None:
    _added(action_workbook, action_name="Dup")
    before = _snapshot(action_workbook)
    reply = _try_add(action_workbook, action_name="dup")
    assert reply.startswith("Error"), reply
    assert _snapshot(action_workbook) == before


def test_remove_unknown_action_is_an_error(action_workbook: Path) -> None:
    params = RemoveActionInput.model_validate(
        {"filepath": str(action_workbook), "action_name": "Nope"}
    )
    reply = asyncio.run(tableau_remove_action(params))
    assert reply.startswith("Error"), reply


_REGION_TO_ORDER_DATE = (
    "tsl:Dash?%5Bfederated.sales%5D.%5Bnone%3AOrder%20Date%3Aok%5D"
    "~s0=<[federated.sales].[none:Region:nk]~na>"
)


def test_one_field_mapping_writes_link_before_command(
    action_workbook: Path, schema_errors: Errors
) -> None:
    action = _added(action_workbook, field_mappings={"Region": "Order Date"})
    tags = [child.tag for child in action]
    assert tags.index("link") < tags.index("command")
    links = action.findall("link")
    assert len(links) == 1
    assert links[0].get("caption") == "A"
    assert links[0].get("expression") == _REGION_TO_ORDER_DATE
    params = _params(action)
    assert params["field-captions"] == "Region"
    assert "special-fields" not in params
    assert schema_errors(action_workbook) == []


def test_two_field_mappings_share_one_link(
    action_workbook: Path, schema_errors: Errors
) -> None:
    action = _added(
        action_workbook,
        field_mappings={"Region": "Order Date", "Order Date": "Region"},
    )
    links = action.findall("link")
    assert len(links) == 1
    assert links[0].get("expression") == (
        "tsl:Dash?%5Bfederated.sales%5D.%5Bnone%3AOrder%20Date%3Aok%5D"
        "~s0=<[federated.sales].[none:Region:nk]~na>"
        "&%5Bfederated.sales%5D.%5Bnone%3ARegion%3Ank%5D"
        "~s0=<[federated.sales].[none:Order Date:ok]~na>"
    )
    assert _params(action)["field-captions"] == "Region,Order Date"
    assert schema_errors(action_workbook) == []


def test_field_mapping_encodes_dashboard_name(
    action_workbook: Path, schema_errors: Errors
) -> None:
    db = _root(action_workbook).find("./dashboards/dashboard[@name='Dash']")
    assert db is not None
    db.set("name", "My Dash")
    action = _added(
        action_workbook,
        dashboard_name="My Dash",
        field_mappings={"Region": "Region"},
    )
    link = action.find("link")
    assert link is not None
    assert link.get("expression", "").startswith("tsl:My%20Dash?")
    assert schema_errors(action_workbook) == []


@pytest.mark.parametrize(
    "mappings",
    [{"Nope": "Region"}, {"Region": "Nope"}, {"Region": 1}, {1: "Region"}],
)
def test_bad_field_mapping_is_an_error(
    action_workbook: Path, mappings: dict[Any, Any]
) -> None:
    before = _snapshot(action_workbook)
    reply = _try_add(action_workbook, field_mappings=mappings)
    assert reply.startswith("Error: "), reply
    assert _snapshot(action_workbook) == before


def test_unknown_mapped_field_is_named(action_workbook: Path) -> None:
    reply = _try_add(action_workbook, field_mappings={"Region": "Nope"})
    assert "Field 'Nope' not found" in reply


def test_targets_on_different_datasources_are_an_error(
    action_workbook: Path,
) -> None:
    sales = _root(action_workbook).find("./datasources/datasource")
    assert sales is not None
    other = copy.deepcopy(sales)
    other.set("name", "federated.other")
    sales.addnext(other)
    params = CreateWorksheetInput.model_validate(
        {
            "filepath": str(action_workbook),
            "worksheet_name": "Other",
            "rows": [],
            "cols": ["Region"],
            "datasource_name": "federated.other",
        }
    )
    reply = asyncio.run(tableau_create_worksheet(params))
    assert "Created worksheet" in reply, reply
    db = _root(action_workbook).find("./dashboards/dashboard[@name='Dash']")
    assert db is not None
    zones = db.find("zones")
    assert zones is not None
    _add_zone(zones[0], zones, 0, 0, 100, 100, {"name": "Other"})
    before = _snapshot(action_workbook)
    reply = _try_add(
        action_workbook,
        target_worksheets=["Sheet 2", "Other"],
        field_mappings={"Region": "Region"},
    )
    assert reply.startswith("Error: "), reply
    assert "different datasources" in reply
    assert _snapshot(action_workbook) == before


def test_empty_field_mappings_filter_all_fields(
    action_workbook: Path, schema_errors: Errors
) -> None:
    action = _added(action_workbook, field_mappings={})
    assert action.find("link") is None
    assert _params(action)["special-fields"] == "all"
    assert "field-captions" not in _params(action)
    assert schema_errors(action_workbook) == []
