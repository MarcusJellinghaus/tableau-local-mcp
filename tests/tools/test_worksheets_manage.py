"""tableau_set_worksheet_title: font checks, and hiding and showing the title again."""

import asyncio
from pathlib import Path
from typing import Any

from lxml import etree

from tableau_local_mcp import state
from tableau_local_mcp.tools.worksheets_manage import (
    SetWorksheetTitleInput,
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
