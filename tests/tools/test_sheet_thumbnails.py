"""Renaming a worksheet keeps its preview image (``<thumbnails>``) consistent.

The tools edit a copy of the cached tree, so each test reads the previews again
after a tool call.
"""

import asyncio
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

from lxml import etree

from tableau_local_mcp import state
from tableau_local_mcp.tools.actions import AddActionInput, tableau_add_action
from tableau_local_mcp.tools.worksheets_create import (
    DuplicateWorksheetInput,
    tableau_duplicate_worksheet,
)
from tableau_local_mcp.tools.worksheets_manage import (
    RenameWorksheetInput,
    tableau_rename_worksheet,
)
from tableau_local_mcp.workbook_io import _check_path, _parse_workbook
from tableau_local_mcp.xml_order import (
    _ACTIONS_ORDER,
    _WORKBOOK_ORDER,
    _insert_in_order,
)

Errors = Callable[[Path], list[str]]

SAMPLE = Path(__file__).parents[1] / "sample_workbooks" / "basic" / "demo.twbx"


def _root(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


def _add_thumbnails(path: Path, *names: str) -> None:
    """Add ``<thumbnail height='1' name=… width='1'/>`` per name to the cached tree."""
    root = _root(path)
    thumbnails = root.find("thumbnails")
    if thumbnails is None:
        thumbnails = _insert_in_order(root, "thumbnails", _WORKBOOK_ORDER)
    for name in names:
        etree.SubElement(thumbnails, "thumbnail", height="1", name=name, width="1")


def _thumbnail_elems(path: Path) -> list[etree._Element]:
    return list(_root(path).iterfind("thumbnails/thumbnail"))


def _thumbnails(path: Path) -> list[str | None]:
    return [t.get("name") for t in _thumbnail_elems(path)]


def _rename(path: Path, old: str, new: str) -> str:
    params = RenameWorksheetInput.model_validate(
        {"filepath": str(path), "old_name": old, "new_name": new}
    )
    reply: str = asyncio.run(tableau_rename_worksheet(params))
    assert reply.startswith("Renamed worksheet"), reply
    return reply


def _add_filter(path: Path, **kwargs: Any) -> None:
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


def test_rename_renames_preview(action_workbook: Path, schema_errors: Errors) -> None:
    _add_thumbnails(action_workbook, "Sheet 1", "Sheet 3")
    _rename(action_workbook, "Sheet 1", "Sales")
    assert _thumbnails(action_workbook) == ["Sales", "Sheet 3"]
    assert schema_errors(action_workbook) == []


def test_rename_renames_preview_of_sample(tmp_path: Path) -> None:
    path = tmp_path / "demo.twbx"
    shutil.copyfile(SAMPLE, path)
    before = [t.text for t in _parse_workbook(str(path)).iter("thumbnail")]
    assert len(before) == 1
    _rename(path, "Sheet 1", "Sales")
    assert _thumbnails(path) == ["Sales"]
    assert [t.text for t in _thumbnail_elems(path)] == before


def test_rename_to_same_name_changes_nothing(action_workbook: Path) -> None:
    _add_thumbnails(action_workbook, "Sheet 1", "Sheet 3")
    reply = _rename(action_workbook, "Sheet 1", "Sheet 1")
    assert reply == "Renamed worksheet 'Sheet 1' → 'Sheet 1'. Not saved yet."
    assert _thumbnails(action_workbook) == ["Sheet 1", "Sheet 3"]


def test_rename_keeps_special_characters(action_workbook: Path) -> None:
    name = "Ümsatz \"Q1\" [neu] & 'alt'"
    _add_thumbnails(action_workbook, "Sheet 1", "Sheet 3")
    _rename(action_workbook, "Sheet 1", name)
    assert _thumbnails(action_workbook) == [name, "Sheet 3"]


def test_rename_deletes_leftover_preview_of_new_name(action_workbook: Path) -> None:
    _add_thumbnails(action_workbook, "Sheet 1", "Sales", "Sheet 3")
    _thumbnail_elems(action_workbook)[0].set("height", "7")
    _rename(action_workbook, "Sheet 1", "Sales")
    assert _thumbnails(action_workbook) == ["Sales", "Sheet 3"]
    assert _thumbnail_elems(action_workbook)[0].get("height") == "7"


def test_rename_keeps_preview_a_dashboard_shares(action_workbook: Path) -> None:
    root = _root(action_workbook)
    dashboard = root.find("./dashboards/dashboard[@name='Dash']")
    window = root.find("./windows/window[@class='dashboard'][@name='Dash']")
    assert dashboard is not None
    assert window is not None
    dashboard.set("name", "Sheet 4")
    window.set("name", "Sheet 4")
    _add_thumbnails(action_workbook, "Sheet 4", "Sheet 3")
    _rename(action_workbook, "Sheet 4", "X")
    assert _thumbnails(action_workbook) == ["Sheet 4", "Sheet 3"]


def test_rename_without_thumbnails_creates_none(action_workbook: Path) -> None:
    _rename(action_workbook, "Sheet 1", "Sales")
    assert _root(action_workbook).find("thumbnails") is None


def test_reply_names_only_the_window(sheet_workbook: Callable[..., Path]) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    reply = _rename(path, "Sheet 1", "Sales")
    assert reply == (
        "Renamed worksheet 'Sheet 1' → 'Sales'. Also updated: window. Not saved yet."
    )


def test_reply_names_everything_updated(action_workbook: Path) -> None:
    _add_filter(action_workbook)
    _add_thumbnails(action_workbook, "Sheet 1", "Sheet 3")
    reply = _rename(action_workbook, "Sheet 1", "Sales")
    assert reply == (
        "Renamed worksheet 'Sheet 1' → 'Sales'. Also updated: window, preview image,"
        " 1 dashboard zone, 1 action. Not saved yet."
    )


def test_reply_counts_actions_not_references(action_workbook: Path) -> None:
    root = _root(action_workbook)
    actions = root.find("actions")
    if actions is None:
        actions = _insert_in_order(root, "actions", _WORKBOOK_ORDER)
    action = _insert_in_order(actions, "action", _ACTIONS_ORDER)
    action.set("caption", "Hand")
    action.set("name", "[Action9_HAND]")
    etree.SubElement(action, "activation", type="on-select")
    etree.SubElement(action, "source", type="sheet", worksheet="Sheet 4")
    command = etree.SubElement(action, "command", command="tsc:tsl-filter")
    etree.SubElement(command, "param", name="target", value="Sheet 4")

    reply = _rename(action_workbook, "Sheet 4", "Fourth")

    renamed = _root(action_workbook).find("./actions/action[@name='[Action9_HAND]']")
    assert renamed is not None
    renamed_source = renamed.find("source")
    renamed_param = renamed.find("command/param")
    assert renamed_source is not None
    assert renamed_param is not None
    assert renamed_source.get("worksheet") == "Fourth"
    assert renamed_param.get("value") == "Fourth"
    assert reply.endswith(" 1 action. Not saved yet."), reply


def test_duplicate_gives_copy_no_preview(action_workbook: Path) -> None:
    _add_thumbnails(action_workbook, "Sheet 1", "Sheet 3")
    params = DuplicateWorksheetInput.model_validate(
        {
            "filepath": str(action_workbook),
            "source_worksheet": "Sheet 1",
            "new_name": "Copy",
        }
    )
    reply = asyncio.run(tableau_duplicate_worksheet(params))
    assert not reply.startswith("Error"), reply
    assert _thumbnails(action_workbook) == ["Sheet 1", "Sheet 3"]
