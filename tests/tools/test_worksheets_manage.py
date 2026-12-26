"""tableau_set_worksheet_title, _size, tableau_remove_worksheet and _rename_worksheet.

Title: font checks, and hiding and showing the title again. Size: what has no form in
the workbook is refused, and the mode never goes to ``<view>``. Remove: the only
worksheet stays. Rename: the filepath loses its outer spaces, the sheet names don't.
"""

import asyncio
from collections.abc import Callable
from pathlib import Path
from typing import Any

from lxml import etree

from tableau_local_mcp import state
from tableau_local_mcp.tools.worksheets_manage import (
    RemoveWorksheetInput,
    RenameWorksheetInput,
    SetWorksheetSizeInput,
    SetWorksheetTitleInput,
    tableau_remove_worksheet,
    tableau_rename_worksheet,
    tableau_set_worksheet_size,
    tableau_set_worksheet_title,
)
from tableau_local_mcp.workbook_io import _check_path


def _set_title(path: Path, **args: Any) -> str:
    params = SetWorksheetTitleInput.model_validate(
        {"filepath": str(path), "worksheet_name": "Sheet 1", **args}
    )
    reply: str = asyncio.run(tableau_set_worksheet_title(params))
    return reply


def _root(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


def _title_cards(root: etree._Element) -> list[etree._Element]:
    return [
        card
        for win in root.findall("./windows/window")
        if win.get("name") == "Sheet 1"
        for card in win.iter("card")
        if card.get("type") == "title"
    ]


def test_font_size_with_unit_is_an_error(dashboard_workbook: Path) -> None:
    reply = _set_title(dashboard_workbook, title_text="T", font_size="9pt")
    assert reply.startswith("Error"), reply
    assert _root(dashboard_workbook).find(".//worksheet/layout-options") is None


def test_hide_then_set_restores_card_and_zone(dashboard_workbook: Path) -> None:
    reply = _set_title(dashboard_workbook, title_text="", hide_title=True)
    assert not reply.startswith("Error"), reply
    root = _root(dashboard_workbook)
    assert _title_cards(root) == []
    zones = [z for z in root.iter("zone") if z.get("name") == "Sheet 1"]
    assert zones
    assert all(z.get("show-title") == "false" for z in zones)

    reply = _set_title(dashboard_workbook, title_text="Back")
    assert not reply.startswith("Error"), reply
    root = _root(dashboard_workbook)
    assert len(_title_cards(root)) == 1
    assert all(
        z.get("show-title") is None
        for z in root.iter("zone")
        if z.get("name") == "Sheet 1"
    )


def _set_size(path: Path, **args: Any) -> str:
    params = SetWorksheetSizeInput.model_validate(
        {"filepath": str(path), "worksheet_name": "Sheet 1", **args}
    )
    reply: str = asyncio.run(tableau_set_worksheet_size(params))
    return reply


def _view_size_attrs(root: etree._Element) -> list[str]:
    return [
        attr
        for view in root.iter("view")
        for attr in ("fit", "width", "height")
        if view.get(attr) is not None
    ]


def test_fixed_size_is_an_error(dashboard_workbook: Path) -> None:
    reply = _set_size(dashboard_workbook, fit="fixed", width=800, height=600)
    assert reply.startswith("Error"), reply
    root = _root(dashboard_workbook)
    assert _view_size_attrs(root) == []
    assert root.find(".//window/viewpoint/zoom") is None


def test_size_writes_nothing_to_view(dashboard_workbook: Path) -> None:
    reply = _set_size(dashboard_workbook, fit="fit-width")
    assert not reply.startswith("Error"), reply
    assert _view_size_attrs(_root(dashboard_workbook)) == []


def test_standard_without_zoom_changes_nothing(dashboard_workbook: Path) -> None:
    reply = _set_size(dashboard_workbook, fit="standard")
    assert not reply.startswith(("Error", "✅")), reply
    assert "nothing changed" in reply


def test_removing_the_only_worksheet_is_an_error(
    sheet_workbook: Callable[..., Path],
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    before = etree.tostring(_root(path))
    params = RemoveWorksheetInput.model_validate(
        {"filepath": str(path), "worksheet_name": "Sheet 1"}
    )
    reply = asyncio.run(tableau_remove_worksheet(params))
    assert reply == (
        "Error: 'Sheet 1' is the workbook's only worksheet;"
        " a workbook keeps at least one."
    ), reply
    assert etree.tostring(_root(path)) == before


def test_rename_strips_the_filepath(sheet_workbook: Callable[..., Path]) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    params = RenameWorksheetInput.model_validate(
        {"filepath": f" {path} ", "old_name": "Sheet 1", "new_name": "Renamed"}
    )
    assert params.filepath == str(path)

    reply = asyncio.run(tableau_rename_worksheet(params))
    assert reply.startswith("Renamed worksheet"), reply
    names = [w.get("name") for w in _root(path).findall("./worksheets/worksheet")]
    assert names == ["Renamed"]
