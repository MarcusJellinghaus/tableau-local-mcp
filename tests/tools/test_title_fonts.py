"""Title fonts without title restyle the worksheet title and keep its text."""

from collections.abc import Callable
from pathlib import Path

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp import state
from tableau_local_mcp.checks.report import compare
from tableau_local_mcp.checks.run import check_root
from tableau_local_mcp.tools.worksheets_manage import (
    ModifyWorksheetInput,
    tableau_modify_worksheet,
)
from tableau_local_mcp.workbook_io import _check_path

RunTool = Callable[..., str]
SchemaErrors = Callable[[Path], list[str]]


def _root(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


def _set_title(path: Path, run_tool: RunTool, **fields: object) -> str:
    return run_tool(
        tableau_modify_worksheet,
        ModifyWorksheetInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        **fields,
    )


def _sheet_1(path: Path) -> etree._Element:
    return next(w for w in _root(path).iter("worksheet") if w.get("name") == "Sheet 1")


def _runs(path: Path) -> list[etree._Element]:
    """The <run> elements of the layout title of Sheet 1."""
    ft = _sheet_1(path).find("layout-options/title/formatted-text")
    assert ft is not None
    return list(ft.iter("run"))


def _has_title_card(path: Path) -> bool:
    win = next(
        w
        for w in _root(path).iter("window")
        if w.get("class") == "worksheet" and w.get("name") == "Sheet 1"
    )
    return any(c.get("type") == "title" for c in win.iter("card"))


def _show_title_of_zone(path: Path) -> str | None:
    dash = next(d for d in _root(path).iter("dashboard") if d.get("name") == "D")
    [zone] = [
        z
        for z in dash.iter("zone")
        if z.get("name") == "Sheet 1" and z.get("type-v2") is None
    ]
    return zone.get("show-title")


@pytest.fixture
def styled_title(dashboard_workbook: Path, run_tool: RunTool) -> Path:
    """dashboard_workbook whose Sheet 1 title has a bold and an italic run."""
    _set_title(dashboard_workbook, run_tool, title="<b>Sales</b> by <i>Region</i>")
    return dashboard_workbook


def test_font_alone_keeps_text_runs_bold_and_italic(
    styled_title: Path, run_tool: RunTool
) -> None:
    path = styled_title
    reply = _set_title(
        path,
        run_tool,
        title_font_size="14",
        title_font_color="#333333",
        title_font_name="Arial",
    )
    assert reply == "Modified worksheet 'Sheet 1'."
    runs = _runs(path)
    assert [r.text for r in runs] == ["Sales", " by ", "Region"]
    assert [(r.get("bold"), r.get("italic")) for r in runs] == [
        ("true", None),
        (None, None),
        (None, "true"),
    ]
    for run in runs:
        assert run.get("fontsize") == "14"
        assert run.get("fontcolor") == "#333333"
        assert run.get("fontname") == "Arial"


def test_one_font_option_leaves_the_others_alone(
    dashboard_workbook: Path, run_tool: RunTool
) -> None:
    path = dashboard_workbook
    _set_title(path, run_tool, title="Sales", title_font_size="12")
    _set_title(path, run_tool, title_font_color="#FF0000")
    [run] = _runs(path)
    assert (run.text, run.get("fontsize"), run.get("fontcolor")) == (
        "Sales",
        "12",
        "#FF0000",
    )


def test_font_alone_on_a_sheet_without_title_writes_sheet_name(
    dashboard_workbook: Path, run_tool: RunTool
) -> None:
    path = dashboard_workbook
    assert _sheet_1(path).find("layout-options/title") is None
    _set_title(path, run_tool, title_font_size="16")
    [run] = _runs(path)
    assert (run.text, run.get("fontsize")) == ("<Sheet Name>", "16")


def test_font_alone_after_a_deleted_title_writes_sheet_name(
    styled_title: Path, run_tool: RunTool
) -> None:
    path = styled_title
    _set_title(path, run_tool, title="")
    assert _sheet_1(path).find("layout-options/title") is None
    _set_title(path, run_tool, title_font_name="Arial")
    [run] = _runs(path)
    assert (run.text, run.get("fontname")) == ("<Sheet Name>", "Arial")


@pytest.mark.parametrize("hidden", [True, False], ids=["hidden", "shown"])
def test_font_alone_leaves_the_title_hidden_or_shown(
    styled_title: Path, run_tool: RunTool, hidden: bool
) -> None:
    path = styled_title
    if hidden:
        _set_title(path, run_tool, hide_title=True)
    _set_title(path, run_tool, title_font_size="14")
    assert _has_title_card(path) is not hidden
    assert _show_title_of_zone(path) == ("false" if hidden else None)
    assert [r.text for r in _runs(path)] == ["Sales", " by ", "Region"]


def test_font_with_hide_title_restyles_and_hides(
    styled_title: Path, run_tool: RunTool
) -> None:
    path = styled_title
    reply = _set_title(path, run_tool, title_font_size="14", hide_title=True)
    assert reply == "Modified worksheet 'Sheet 1'."
    assert [r.get("fontsize") for r in _runs(path)] == ["14", "14", "14"]
    assert [r.text for r in _runs(path)] == ["Sales", " by ", "Region"]
    assert not _has_title_card(path)
    assert _show_title_of_zone(path) == "false"


@pytest.mark.parametrize(
    "fonts",
    [
        {"title_font_size": "9pt"},
        {"title_font_color": "red"},
        {"title_font_size": "0"},
    ],
    ids=["size", "color", "zero"],
)
def test_bad_font_alone_changes_nothing(
    styled_title: Path, run_tool: RunTool, fonts: dict[str, object]
) -> None:
    path = styled_title
    before = etree.tostring(_root(path))
    with pytest.raises(ToolFailure):
        _set_title(path, run_tool, **fonts)
    assert etree.tostring(_root(path)) == before


@pytest.mark.parametrize("titled", [True, False], ids=["titled", "untitled"])
def test_restyled_title_is_valid_and_adds_no_finding(
    dashboard_workbook: Path,
    run_tool: RunTool,
    schema_errors: SchemaErrors,
    titled: bool,
) -> None:
    path = dashboard_workbook
    if titled:
        _set_title(path, run_tool, title="<b>Sales</b> by Region")
    found_before = check_root(_root(path))
    _set_title(
        path,
        run_tool,
        title_font_size="14",
        title_font_color="#333333",
        title_font_name="Arial",
    )
    assert schema_errors(path) == []
    new, _ = compare(found_before, check_root(_root(path)))
    assert [finding.text for finding in new] == []
