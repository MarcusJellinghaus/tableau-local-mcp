"""modify_worksheet: each input alone, together, left out, and refused.

A call changes only what it names; a call that leaves the workbook as it was replies
``No change`` and stores nothing. The rename runs last, so the other changes land on the
renamed sheet.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import ValidationError
from schema_cases.cases_worksheets import _no_sheet_2_window
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp import state
from tableau_local_mcp.tools.worksheets_manage import (
    ModifyWorksheetInput,
    modify_worksheet,
)
from tableau_local_mcp.workbook_io import _check_path, _tree_hash

RunTool = Callable[..., str]
SchemaErrors = Callable[[Path], list[str]]


@pytest.fixture
def path(write_twb: Callable[[str], Path]) -> Path:
    """BASE_TWB: Sheet 1 on dashboard Dash, Sheet 2 on no dashboard."""
    return write_twb(BASE_TWB)


def _modify(path: Path, run_tool: RunTool, **fields: Any) -> str:
    fields.setdefault("worksheet_name", "Sheet 1")
    return run_tool(
        modify_worksheet, ModifyWorksheetInput, file_path=str(path), **fields
    )


def _tree(path: Path) -> etree._ElementTree:
    return state.context.workbooks[_check_path(str(path))]


def _root(path: Path) -> etree._Element:
    return _tree(path).getroot()


def _sheet(path: Path, name: str) -> etree._Element:
    sheet = next(
        (
            w
            for w in _root(path).findall("worksheets/worksheet")
            if w.get("name") == name
        ),
        None,
    )
    assert sheet is not None, name
    return sheet


def _window(path: Path, name: str) -> etree._Element | None:
    return next(
        (
            w
            for w in _root(path).findall("windows/window[@class='worksheet']")
            if w.get("name") == name
        ),
        None,
    )


def _marks(path: Path, name: str) -> list[str | None]:
    return [m.get("class") for m in _sheet(path, name).iter("mark")]


def _title_texts(path: Path, name: str) -> list[str]:
    runs = _sheet(path, name).findall("layout-options/title/formatted-text/run")
    return [run.text or "" for run in runs]


@pytest.mark.parametrize(
    "fields",
    [
        {"new_name": "Main"},
        {"mark_type": "Bar"},
        {"fit": "fit-width"},
        {"hidden": False},
        {"title": "T"},
        {"hide_title": True},
        {"title_font_name": "Arial"},
        {"title_font_size": "14"},
        {"title_font_color": "#333333"},
    ],
    ids=lambda fields: next(iter(fields)),
)
def test_each_input_alone_changes_the_sheet(
    path: Path, run_tool: RunTool, schema_errors: SchemaErrors, fields: dict[str, Any]
) -> None:
    reply = _modify(path, run_tool, **fields)
    assert reply.startswith("Modified worksheet 'Sheet 1'"), reply
    assert schema_errors(path) == []


def test_all_inputs_land_on_the_renamed_sheet(
    path: Path, run_tool: RunTool, schema_errors: SchemaErrors
) -> None:
    reply = _modify(
        path,
        run_tool,
        worksheet_name="sheet 1",
        new_name="Main",
        mark_type="Bar",
        fit="entire-view",
        hidden=False,
        title="T",
        title_font_size="14",
    )
    assert reply.startswith("Modified worksheet 'Sheet 1' → 'Main'."), reply
    assert _marks(path, "Main") == ["Bar"]
    assert _title_texts(path, "Main") == ["T"]
    window = _window(path, "Main")
    assert window is not None
    assert window.get("hidden") is None
    assert window.xpath("viewpoint/zoom/@type") == ["entire-view"]
    assert _window(path, "Sheet 1") is None
    assert not _root(path).xpath("//*[@name='Sheet 1']")
    assert schema_errors(path) == []


def test_rename_to_the_same_name_still_changes_the_mark_type(
    path: Path, run_tool: RunTool
) -> None:
    reply = _modify(path, run_tool, new_name="Sheet 1", mark_type="Line")
    assert reply == "Modified worksheet 'Sheet 1'."
    assert _marks(path, "Sheet 1") == ["Line"]


def test_an_equal_call_changes_nothing(path: Path, run_tool: RunTool) -> None:
    fields = {"mark_type": "Bar", "title": "T", "fit": "fit-width", "hidden": True}
    _modify(path, run_tool, worksheet_name="Sheet 2", **fields)
    tree = _tree(path)
    before = _tree_hash(tree)

    reply = _modify(path, run_tool, worksheet_name="Sheet 2", **fields)

    assert reply == "No change: worksheet 'Sheet 2' already looks like this."
    assert _tree(path) is tree
    assert _tree_hash(tree) == before


def test_the_name_is_found_ignoring_case(path: Path, run_tool: RunTool) -> None:
    reply = _modify(path, run_tool, worksheet_name="SHEET 2", mark_type="Bar")
    assert reply == "Modified worksheet 'Sheet 2'."
    assert _marks(path, "Sheet 2") == ["Bar"]


def test_a_wrong_name_lists_the_sheets(path: Path, run_tool: RunTool) -> None:
    with pytest.raises(ToolFailure) as caught:
        _modify(path, run_tool, worksheet_name="Nope", mark_type="Bar")
    assert (
        str(caught.value) == "Worksheet 'Nope' not found. Available: Sheet 1, Sheet 2"
    )


@pytest.mark.parametrize("text", ["", "   "], ids=["empty", "spaces"])
def test_a_blank_title_deletes_the_own_title(
    path: Path, run_tool: RunTool, text: str
) -> None:
    _modify(path, run_tool, title="Old")
    _modify(path, run_tool, title=text)
    assert _sheet(path, "Sheet 1").find("layout-options") is None
    window = _window(path, "Sheet 1")
    assert window is not None
    assert "title" in [c.get("type") for c in window.iter("card")]


def test_a_blank_title_with_hide_title_deletes_and_hides(
    path: Path, run_tool: RunTool
) -> None:
    _modify(path, run_tool, title="Old")
    _modify(path, run_tool, title=" ", hide_title=True)
    assert _sheet(path, "Sheet 1").find("layout-options") is None
    window = _window(path, "Sheet 1")
    assert window is not None
    assert "title" not in [c.get("type") for c in window.iter("card")]
    assert _root(path).xpath("//zone[@name='Sheet 1']/@show-title") == ["false"]


@pytest.mark.parametrize("mark_type", ["", "  "], ids=["empty", "spaces"])
def test_an_empty_mark_type_is_refused(
    path: Path, run_tool: RunTool, mark_type: str
) -> None:
    with pytest.raises(ToolFailure, match="^mark_type must not be empty"):
        _modify(path, run_tool, mark_type=mark_type, title="T")


@pytest.mark.parametrize("name", ["", "  "], ids=["empty", "spaces"])
def test_an_empty_title_font_name_creates_no_title(
    path: Path, run_tool: RunTool, name: str
) -> None:
    # A sheet read first, so the refused call has a loaded workbook to leave alone
    _modify(path, run_tool, mark_type="Bar")
    with pytest.raises(ToolFailure, match="^title_font_name must not be empty"):
        _modify(path, run_tool, title_font_name=name)
    assert _sheet(path, "Sheet 1").find("layout-options") is None


def test_an_empty_title_font_name_keeps_the_old_title_font(
    path: Path, run_tool: RunTool
) -> None:
    _modify(path, run_tool, title="Old", title_font_size="15")
    with pytest.raises(ToolFailure, match="^title_font_name must not be empty"):
        _modify(path, run_tool, title="New", title_font_name="")
    assert _title_texts(path, "Sheet 1") == ["Old"]
    run = _sheet(path, "Sheet 1").find("layout-options/title/formatted-text/run")
    assert run is not None
    assert run.get("fontsize") == "15"


def test_fit_left_out_keeps_the_size_mode(path: Path, run_tool: RunTool) -> None:
    _modify(path, run_tool, fit="fit-width")
    _modify(path, run_tool, mark_type="Bar", hidden=False)
    window = _window(path, "Sheet 1")
    assert window is not None
    assert window.xpath("viewpoint/zoom/@type") == ["fit-width"]


def test_a_title_creates_no_window(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(_no_sheet_2_window(BASE_TWB))
    _modify(path, run_tool, worksheet_name="Sheet 2", title="T")
    assert _window(path, "Sheet 2") is None


def test_standard_fit_without_a_window_changes_nothing(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(_no_sheet_2_window(BASE_TWB))
    reply = _modify(path, run_tool, worksheet_name="Sheet 2", fit="standard")
    assert reply == "No change: worksheet 'Sheet 2' already looks like this."
    assert _window(path, "Sheet 2") is None


_FONT_DROPPED = "The title's old font was dropped."
_SETTINGS_DROPPED = "The title's old font settings not passed in were dropped."


@pytest.mark.parametrize(
    ("second", "note"),
    [
        ({"title": "New"}, _FONT_DROPPED),
        ({"title": "New", "title_font_color": "#FF0000"}, _SETTINGS_DROPPED),
        ({"title": "New", "title_font_size": "12"}, None),
        ({"title_font_color": "#FF0000"}, None),
    ],
    ids=["text_only", "other_font_setting", "same_font_setting", "font_only"],
)
def test_a_new_title_notes_the_dropped_font(
    path: Path, run_tool: RunTool, second: dict[str, str], note: str | None
) -> None:
    _modify(path, run_tool, title="Old", title_font_size="15")
    reply = _modify(path, run_tool, **second)
    expected = " ".join(filter(None, ["Modified worksheet 'Sheet 1'.", note]))
    assert reply == expected


def test_a_title_without_font_gives_no_font_note(path: Path, run_tool: RunTool) -> None:
    _modify(path, run_tool, title="Old")
    assert _FONT_DROPPED not in _modify(path, run_tool, title="New")


@pytest.mark.parametrize("unknown", ["title_text", "old_name", "font_size", "width"])
def test_unknown_inputs_are_refused(path: Path, unknown: str) -> None:
    with pytest.raises(ValidationError, match=unknown):
        ModifyWorksheetInput.model_validate(
            {"file_path": str(path), "worksheet_name": "Sheet 1", unknown: "x"}
        )


def test_an_explicit_null_counts_as_left_out(path: Path, run_tool: RunTool) -> None:
    _modify(path, run_tool, title="Kept")
    reply = _modify(path, run_tool, mark_type="Bar", title=None)
    assert reply == "Modified worksheet 'Sheet 1'."
    assert _title_texts(path, "Sheet 1") == ["Kept"]


def test_a_call_of_nulls_only_is_refused(path: Path, run_tool: RunTool) -> None:
    with pytest.raises(ToolFailure, match="^No changes specified."):
        _modify(path, run_tool, new_name=None, mark_type=None, title=None, hidden=None)
