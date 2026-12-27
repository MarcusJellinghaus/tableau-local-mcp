"""The sheet lists: one plain line per worksheet."""

import re
from collections.abc import Callable
from pathlib import Path

from tableau_local_mcp.tools.dashboards import (
    ListDashboardsInput,
    tableau_list_dashboards,
)
from tableau_local_mcp.tools.worksheets_manage import (
    ListWorksheetsInput,
    tableau_list_worksheets,
)


def _sheet(name: str, ds: str = "federated.a", mark: str = "Bar") -> str:
    datasources = "<datasource name='Parameters' />" + (
        f"<datasource name='{ds}' />" if ds else ""
    )
    marks = f"<mark class='{mark}' />" if mark else ""
    return (
        f"<worksheet name='{name}'><table><view><datasources>{datasources}"
        f"</datasources></view><panes><pane>{marks}</pane></panes>"
        "<rows /><cols /></table></worksheet>"
    )


_DATASOURCES = (
    "<datasource name='Parameters' />"
    "<datasource caption='Sales' name='federated.a' />"
    "<datasource caption='Targets' name='federated.b' />"
)


def _workbook(
    sheets: str, datasources: str = _DATASOURCES, story: str = "", windows: str = ""
) -> str:
    return (
        "<?xml version='1.0' encoding='utf-8'?>\n<workbook version='18.1'>"
        f"<datasources>{datasources}</datasources>"
        f"<worksheets>{sheets}</worksheets>"
        f"<dashboards>{story}</dashboards><windows>{windows}</windows></workbook>\n"
    )


def _worksheets(run_tool: Callable[..., str], path: Path) -> str:
    return run_tool(tableau_list_worksheets, ListWorksheetsInput, filepath=str(path))


def test_every_sheet_is_a_line_with_hidden_mark_and_caption(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    twb = _workbook(
        _sheet("Sheet 1")
        + _sheet("Sheet 2", ds="federated.b", mark="Automatic")
        + _sheet("Sheet 3", ds="", mark=""),
        windows="<window class='worksheet' hidden='true' name='Sheet 2' />",
    )

    reply = _worksheets(run_tool, write_twb(twb))

    assert reply.splitlines() == [
        "3 worksheets",
        "Sheet 1: Bar, Sales",
        "Sheet 2: hidden, Automatic, Targets",
        "Sheet 3",
    ], reply


def test_equal_captions_show_the_internal_names(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    datasources = (
        "<datasource caption='Sales' name='federated.a' />"
        "<datasource caption='Sales' name='federated.b' />"
    )
    twb = _workbook(
        _sheet("Sheet 1") + _sheet("Sheet 2", ds="federated.b"), datasources
    )

    reply = _worksheets(run_tool, write_twb(twb))

    assert reply.splitlines() == [
        "2 worksheets",
        "Sheet 1: Bar, Sales (federated.a)",
        "Sheet 2: Bar, Sales (federated.b)",
    ], reply


def test_copies_nested_in_a_story_are_not_listed(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    story = (
        "<dashboard name='Story 1' type='storyboard'><zones><zone id='1'>"
        "<flipboard><story-points><story-point captured-sheet='Sheet 1' id='1'>"
        f"{_sheet('Story Copy')}"
        "</story-point></story-points></flipboard></zone></zones></dashboard>"
    )
    twb = _workbook(_sheet("Sheet 1"), story=story)

    reply = _worksheets(run_tool, write_twb(twb))

    assert reply == "1 worksheets\nSheet 1: Bar, Sales", reply


def test_many_sheets_stop_after_a_complete_line_without_a_hint(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    names = [f"Sheet {i:04d}" for i in range(1_000)]
    twb = _workbook("".join(_sheet(name) for name in names))

    reply = _worksheets(run_tool, write_twb(twb))

    lines = reply.splitlines()
    assert lines[0] == "1000 worksheets", lines[0]
    assert re.fullmatch(r"\d+ of 1000 shown", lines[-1]), lines[-1]
    shown = int(lines[-1].split()[0])
    assert lines[1:-1] == [f"{name}: Bar, Sales" for name in names[:shown]]


def _dashboard(name: str, sheets: int = 1) -> str:
    zones = "".join(
        f"<zone h='100' id='{i + 3}' name='Sheet 1' w='100' x='0' y='0' />"
        for i in range(sheets)
    )
    return (
        f"<dashboard name='{name}'><size maxheight='800' maxwidth='1300'"
        " minheight='800' minwidth='1300' /><zones><zone h='100000' id='2'"
        f" type-v2='layout-basic' w='100000' x='0' y='0'>{zones}</zone></zones>"
        "</dashboard>"
    )


def _dashboards(run_tool: Callable[..., str], path: Path) -> str:
    return run_tool(tableau_list_dashboards, ListDashboardsInput, filepath=str(path))


def test_every_dashboard_and_story_is_a_line_without_nested_copies(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    story = (
        "<dashboard name='Story 1' type='storyboard'><zones><zone id='1'>"
        "<flipboard><story-points><story-point captured-sheet='Overview' id='1'>"
        f"{_dashboard('Story Copy')}"
        "</story-point></story-points></flipboard></zone></zones></dashboard>"
    )
    twb = _workbook(_sheet("Sheet 1"), story=_dashboard("Overview", 2) + story)

    reply = _dashboards(run_tool, write_twb(twb))

    assert reply.splitlines() == [
        "2 dashboards",
        "Overview 1300×800, 3 zones, 2 sheets",
        "Story 1 (story) automatic, 1 zones, 0 sheets",
    ], reply


def test_many_dashboards_stop_after_a_complete_line_without_a_hint(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    names = [f"Dashboard {i:04d}" for i in range(1_000)]
    twb = _workbook(_sheet("Sheet 1"), story="".join(_dashboard(n) for n in names))

    reply = _dashboards(run_tool, write_twb(twb))

    lines = reply.splitlines()
    assert lines[0] == "1000 dashboards", lines[0]
    assert re.fullmatch(r"\d+ of 1000 shown", lines[-1]), lines[-1]
    shown = int(lines[-1].split()[0])
    assert lines[1:-1] == [f"{n} 1300×800, 2 zones, 1 sheets" for n in names[:shown]]
