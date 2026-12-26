"""Adding and removing actions: bad inputs raise ToolFailure and change nothing."""

import asyncio
import copy
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp import state
from tableau_local_mcp.dashboard_xml import _add_zone
from tableau_local_mcp.tools.actions import (
    AddActionInput,
    RemoveActionInput,
    tableau_add_action,
    tableau_remove_action,
)
from tableau_local_mcp.tools.worksheets_create import (
    CreateWorksheetInput,
    tableau_create_worksheet,
)
from tableau_local_mcp.workbook_io import _check_path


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
    with pytest.raises(ToolFailure, match="is not on dashboard 'Dash'"):
        _try_add(action_workbook, **fields)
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
    with pytest.raises(ToolFailure, match="is not used by .* actions; omit it"):
        _try_add(action_workbook, **fields)
    assert _snapshot(action_workbook) == before


def test_url_action_with_field_mappings_changes_nothing(action_workbook: Path) -> None:
    before = _snapshot(action_workbook)
    with pytest.raises(ToolFailure, match="field_mappings is not used by URL actions"):
        _try_add(
            action_workbook,
            action_type="url",
            url="https://example.com",
            target_worksheets=None,
            field_mappings={"Region": "Region"},
        )
    assert _snapshot(action_workbook) == before


def test_comma_in_excluded_sheet_name_is_an_error(action_workbook: Path) -> None:
    root = _root(action_workbook)
    for elem in root.iter("worksheet", "zone"):
        if elem.get("name") == "Sheet 3":
            elem.set("name", "Sheet, 3")
    before = _snapshot(action_workbook)
    with pytest.raises(ToolFailure, match="Worksheet 'Sheet, 3' has a comma"):
        _try_add(action_workbook)
    assert _snapshot(action_workbook) == before


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        ({"dashboard_name": "Nope"}, "^Dashboard 'Nope' not found. Available: "),
        ({"source_worksheets": ["Nope"]}, "^Source worksheet 'Nope' not found."),
        ({"target_worksheets": ["Nope"]}, "^Target worksheet 'Nope' not found."),
        ({"target_worksheets": None}, "^target_worksheets is required for filter"),
        ({"target_worksheets": []}, "^target_worksheets is required for filter"),
        (
            {"action_type": "highlight", "target_worksheets": None},
            "^target_worksheets is required for highlight",
        ),
    ],
)
def test_bad_input_is_an_error(
    action_workbook: Path, fields: dict[str, Any], message: str
) -> None:
    before = _snapshot(action_workbook)
    with pytest.raises(ToolFailure, match=message):
        _try_add(action_workbook, **fields)
    assert _snapshot(action_workbook) == before


def test_url_action_without_url_is_an_error(action_workbook: Path) -> None:
    with pytest.raises(ToolFailure, match="^'url' is required for URL actions.$"):
        _try_add(action_workbook, action_type="url", target_worksheets=None)


def test_duplicate_action_name_is_an_error(action_workbook: Path) -> None:
    reply = _try_add(action_workbook, action_name="Dup")
    assert reply.startswith("Successfully"), reply
    before = _snapshot(action_workbook)
    with pytest.raises(ToolFailure, match="^An action named 'dup' already exists.$"):
        _try_add(action_workbook, action_name="dup")
    assert _snapshot(action_workbook) == before


def test_remove_unknown_action_is_an_error(action_workbook: Path) -> None:
    params = RemoveActionInput.model_validate(
        {"filepath": str(action_workbook), "action_name": "Nope"}
    )
    with pytest.raises(ToolFailure, match="^Action 'Nope' not found. Available: "):
        asyncio.run(tableau_remove_action(params))


@pytest.mark.parametrize(
    ("mappings", "message"),
    [
        ({"Nope": "Region"}, "^Field 'Nope' not found in datasource "),
        ({"Region": "Nope"}, "^Field 'Nope' not found in datasource "),
        ({"Region": 1}, "^field_mappings must map field names to field names"),
        ({1: "Region"}, "^field_mappings must map field names to field names"),
    ],
)
def test_bad_field_mapping_is_an_error(
    action_workbook: Path, mappings: dict[Any, Any], message: str
) -> None:
    before = _snapshot(action_workbook)
    with pytest.raises(ToolFailure, match=message):
        _try_add(action_workbook, field_mappings=mappings)
    assert _snapshot(action_workbook) == before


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
    with pytest.raises(ToolFailure, match="different datasources"):
        _try_add(
            action_workbook,
            target_worksheets=["Sheet 2", "Other"],
            field_mappings={"Region": "Region"},
        )
    assert _snapshot(action_workbook) == before
