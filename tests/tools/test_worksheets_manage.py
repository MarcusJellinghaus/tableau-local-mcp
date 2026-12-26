"""The tools that list, title, size, remove and rename worksheets.

List: hidden sheets are marked. Title: font checks, and hiding and showing the title
again. Size: what has no form in the workbook is refused, and the mode never goes to
``<view>``. Remove: the only worksheet stays. Rename: the filepath loses its outer
spaces, the sheet names don't.
"""

import asyncio
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp import state
from tableau_local_mcp.tools.worksheets_manage import (
    ListWorksheetsInput,
    RemoveWorksheetInput,
    RenameWorksheetInput,
    SetWorksheetSizeInput,
    SetWorksheetTitleInput,
    tableau_list_worksheets,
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
    with pytest.raises(ToolFailure, match="9pt"):
        _set_title(dashboard_workbook, title_text="T", font_size="9pt")
    assert _root(dashboard_workbook).find(".//worksheet/layout-options") is None


def test_title_of_unknown_worksheet_is_an_error(dashboard_workbook: Path) -> None:
    with pytest.raises(ToolFailure, match="^Worksheet 'Nope' not found.$"):
        _set_title(dashboard_workbook, worksheet_name="Nope", title_text="T")


def test_hide_then_set_restores_card_and_zone(dashboard_workbook: Path) -> None:
    reply = _set_title(dashboard_workbook, title_text="", hide_title=True)
    assert reply.startswith("✅ Hidden title"), reply
    root = _root(dashboard_workbook)
    assert _title_cards(root) == []
    zones = [z for z in root.iter("zone") if z.get("name") == "Sheet 1"]
    assert zones
    assert all(z.get("show-title") == "false" for z in zones)

    reply = _set_title(dashboard_workbook, title_text="Back")
    assert reply.startswith("✅ Set title"), reply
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
    with pytest.raises(ToolFailure, match="^A fixed worksheet size has no form"):
        _set_size(dashboard_workbook, fit="fixed", width=800, height=600)
    root = _root(dashboard_workbook)
    assert _view_size_attrs(root) == []
    assert root.find(".//window/viewpoint/zoom") is None


@pytest.mark.parametrize(
    ("args", "match"),
    [
        ({"fit": "huge"}, "^Invalid fit. Use: standard, fit-width"),
        ({"worksheet_name": "Nope"}, "^Worksheet 'Nope' not found.$"),
    ],
    ids=["unknown_fit", "unknown_worksheet"],
)
def test_size_failure_is_an_error(
    dashboard_workbook: Path, args: dict[str, str], match: str
) -> None:
    with pytest.raises(ToolFailure, match=match):
        _set_size(dashboard_workbook, **{"fit": "fit-width", **args})
    assert _root(dashboard_workbook).find(".//window/viewpoint/zoom") is None


def test_size_writes_nothing_to_view(dashboard_workbook: Path) -> None:
    reply = _set_size(dashboard_workbook, fit="fit-width")
    assert reply.startswith("✅ Set size mode"), reply
    assert _view_size_attrs(_root(dashboard_workbook)) == []


def test_standard_without_zoom_is_a_normal_reply(dashboard_workbook: Path) -> None:
    """Asking for the size the sheet already has is no failure: nothing changes."""
    reply = _set_size(dashboard_workbook, fit="standard")
    assert reply == "**Sheet 1** already has the standard size; nothing changed."


def test_removing_the_only_worksheet_is_an_error(
    sheet_workbook: Callable[..., Path],
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    before = etree.tostring(_root(path))
    params = RemoveWorksheetInput.model_validate(
        {"filepath": str(path), "worksheet_name": "Sheet 1"}
    )
    with pytest.raises(
        ToolFailure,
        match="^'Sheet 1' is the workbook's only worksheet; a workbook keeps at least one.$",
    ):
        asyncio.run(tableau_remove_worksheet(params))
    assert etree.tostring(_root(path)) == before


def test_removing_an_unknown_worksheet_is_an_error(
    sheet_workbook: Callable[..., Path],
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    params = RemoveWorksheetInput.model_validate(
        {"filepath": str(path), "worksheet_name": "Nope"}
    )
    with pytest.raises(
        ToolFailure, match="^Worksheet 'Nope' not found.\nAvailable: Sheet 1$"
    ):
        asyncio.run(tableau_remove_worksheet(params))


def test_renaming_an_unknown_worksheet_is_an_error(
    sheet_workbook: Callable[..., Path],
) -> None:
    path = sheet_workbook(["Amount"], ["Region"])
    params = RenameWorksheetInput.model_validate(
        {"filepath": str(path), "old_name": "Nope", "new_name": "Renamed"}
    )
    with pytest.raises(
        ToolFailure, match="^Worksheet 'Nope' not found. Available: Sheet 1$"
    ):
        asyncio.run(tableau_rename_worksheet(params))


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


def _no_sheet_2_window(twb: str) -> str:
    start = twb.index("<window class='worksheet' hidden='true' name='Sheet 2'>")
    end = twb.index("</window>", start) + len("</window>")
    return twb[:start] + twb[end:]


@pytest.mark.parametrize(
    ("tool", "model", "args"),
    [
        pytest.param(
            tableau_set_worksheet_size,
            SetWorksheetSizeInput,
            {"fit": "entire-view"},
            id="size",
        ),
        pytest.param(
            tableau_set_worksheet_title,
            SetWorksheetTitleInput,
            {"title_text": "T"},
            id="title",
        ),
    ],
)
def test_new_window_is_visible(
    write_twb: Callable[[str], Path],
    run_tool: Callable[..., str],
    tool: Any,
    model: Any,
    args: dict[str, Any],
) -> None:
    path = write_twb(_no_sheet_2_window(BASE_TWB))
    reply = run_tool(tool, model, filepath=str(path), worksheet_name="Sheet 2", **args)
    assert not reply.startswith("Error"), reply
    windows = [
        w
        for w in _root(path).findall("./windows/window[@class='worksheet']")
        if w.get("name") == "Sheet 2"
    ]
    assert len(windows) == 1
    assert windows[0].get("hidden") is None


def _list(path: Path) -> str:
    params = ListWorksheetsInput.model_validate({"filepath": str(path)})
    reply: str = asyncio.run(tableau_list_worksheets(params))
    return reply


def test_list_marks_a_hidden_sheet(write_twb: Callable[[str], Path]) -> None:
    twb = BASE_TWB.replace(
        "<window class='worksheet' hidden='true' name='Sheet 1'>",
        "<window class='worksheet' name='Sheet 1'>",
    ).replace(
        "<window class='worksheet' hidden='true' name='Sheet 2'>",
        "<window class='worksheet' hidden='1' name='Sheet 2'>",
    )
    reply = _list(write_twb(twb))
    assert "- **Sheet 1** (mark: Automatic, ds: federated.sales)" in reply, reply
    assert "- **Sheet 2** (hidden, mark: Automatic, ds: federated.sales)" in reply


def test_list_does_not_mark_hidden_false(write_twb: Callable[[str], Path]) -> None:
    twb = BASE_TWB.replace(
        "<window class='worksheet' hidden='true' name='Sheet 1'>",
        "<window class='worksheet' hidden='false' name='Sheet 1'>",
    )
    reply = _list(write_twb(twb))
    assert "- **Sheet 1** (mark: Automatic, ds: federated.sales)" in reply, reply
    assert "- **Sheet 2** (hidden, mark:" in reply
