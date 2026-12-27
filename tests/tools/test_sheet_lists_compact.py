"""The sheet lists: one plain line per worksheet, dashboard or action."""

import re
from collections.abc import Callable
from pathlib import Path
from xml.sax.saxutils import quoteattr

from tableau_local_mcp.action_xml import _mapping_expression
from tableau_local_mcp.tools.actions import (
    ListActionsInput,
    RemoveActionInput,
    tableau_list_actions,
    tableau_remove_action,
)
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
    sheets: str,
    datasources: str = _DATASOURCES,
    story: str = "",
    windows: str = "",
    actions: str = "",
) -> str:
    return (
        "<?xml version='1.0' encoding='utf-8'?>\n<workbook version='18.1'>"
        f"<datasources>{datasources}</datasources>"
        + (f"<actions>{actions}</actions>" if actions else "")
        + f"<worksheets>{sheets}</worksheets>"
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


def _action_dashboard(sheets: list[str]) -> str:
    zones = "".join(
        f"<zone h='100' id='{i + 3}' name={quoteattr(name)} w='100' x='0' y='0' />"
        for i, name in enumerate(sheets)
    )
    return (
        "<dashboard name='Dash'><zones><zone h='100000' id='2'"
        f" type-v2='layout-basic' w='100000' x='0' y='0'>{zones}</zone></zones>"
        "</dashboard>"
    )


def _filter_action(
    caption: str, source: str, exclude: str, extra: str = "", clearing: str = ""
) -> str:
    cleared = f" clearing='{clearing}'" if clearing else ""
    return (
        f"<action caption={quoteattr(caption)} name='[{caption}]'{cleared}>"
        "<activation type='on-select' />"
        f"<source dashboard='Dash' type='sheet' worksheet={quoteattr(source)} />"
        f"{extra}<command command='tsc:tsl-filter'>"
        f"<param name='exclude' value={quoteattr(exclude)} />"
        "<param name='target' value='Dash' /></command></action>"
    )


def _actions_workbook(actions: str, sheets: list[str] | None = None) -> str:
    names = sheets or ["Sheet 1", "Sheet 2", "Sheet 3"]
    datasources = (
        "<datasource name='Parameters'>"
        "<column caption='Rate' datatype='real' name='[Parameter 1]' /></datasource>"
        "<datasource caption='Sales' name='federated.a' />"
    )
    return _workbook(
        "".join(_sheet(name) for name in names),
        datasources,
        story=_action_dashboard(names),
        actions=actions,
    )


def _actions(run_tool: Callable[..., str], path: Path) -> str:
    return run_tool(tableau_list_actions, ListActionsInput, filepath=str(path))


_REGION = "[federated.a].[none:Region:nk]"
_MAPPING = _mapping_expression("Dash", [(_REGION, _REGION)])

_FOUR_ACTIONS = (
    _filter_action(
        "Filter Sales",
        "Sheet 1",
        "Sheet 1",
        extra=f"<link expression={quoteattr(_MAPPING)} />",
        clearing="SA_KEEP",
    )
    + "<action caption='Open' name='[Open]'><activation type='on-hover' />"
    "<source dashboard='Dash' type='sheet' worksheet='Sheet 2' />"
    "<link caption='Open' expression='https://example.com/&lt;Region&gt;' />"
    "</action>" + "<nav-action><activation type='on-select' />"
    "<source dashboard='Dash' type='sheet' worksheet='Sheet 3' />"
    "<params><param name='target' value='Sheet 1' /></params></nav-action>"
    + "<edit-parameter-action caption='SetP' name='[SetP]'>"
    "<activation type='explicit' />"
    "<source dashboard='Dash' type='sheet' worksheet='Sheet 1' /><params>"
    f"<param name='source-field' value='{_REGION}' />"
    "<param name='target-parameter' value='[Parameters].[Parameter 1]' />"
    "</params></edit-parameter-action>"
)


def test_every_action_is_a_line_with_everything_it_does(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    reply = _actions(run_tool, write_twb(_actions_workbook(_FOUR_ACTIONS)))

    assert reply.splitlines() == [
        "4 actions",
        "Filter Sales: Filter, On Select; Sheet 1 → Sheet 2, Sheet 3;"
        f" fields {_REGION} → {_REGION}; clearing Keep selection",
        "Open: URL, On Hover; Sheet 2; url https://example.com/<Region>",
        "Action 3: Go to Sheet, On Select; Sheet 3 → Sheet 1",
        f"SetP: Change Parameter, On Menu; Sheet 1; Field {_REGION}; Parameter Rate",
    ], reply


def test_the_shown_name_removes_the_action(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_actions_workbook(_FOUR_ACTIONS))
    name = _actions(run_tool, path).splitlines()[1].split(":")[0]

    removed = run_tool(
        tableau_remove_action, RemoveActionInput, filepath=str(path), action_name=name
    )

    assert removed.startswith(f"Successfully removed action '{name}'"), removed
    reply = _actions(run_tool, path)
    assert reply.splitlines()[0] == "3 actions", reply
    assert name not in reply


def test_a_sheet_name_with_a_comma_is_quoted(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    sheets = ["Sheet 1", "Sales, net", "Sheet 3"]
    actions = _filter_action("To net", "Sheet 1", "Sheet 1") + (
        "<nav-action caption='From net' name='[From net]'>"
        "<activation type='on-select' />"
        "<source dashboard='Dash' type='sheet' worksheet='Sales, net' />"
        "<params><param name='target' value='Sheet 3' /></params></nav-action>"
    )

    reply = _actions(run_tool, write_twb(_actions_workbook(actions, sheets)))

    assert reply.splitlines()[1:] == [
        'To net: Filter, On Select; Sheet 1 → "Sales, net", Sheet 3',
        'From net: Go to Sheet, On Select; "Sales, net" → Sheet 3',
    ], reply


def test_many_actions_stop_after_a_complete_line_without_a_hint(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    names = [f"Action {i:04d}" for i in range(1_000)]
    actions = "".join(_filter_action(name, "Sheet 1", "Sheet 1") for name in names)

    reply = _actions(run_tool, write_twb(_actions_workbook(actions)))

    lines = reply.splitlines()
    assert lines[0] == "1000 actions", lines[0]
    assert re.fullmatch(r"\d+ of 1000 shown", lines[-1]), lines[-1]
    shown = int(lines[-1].split()[0])
    assert lines[1:-1] == [
        f"{name}: Filter, On Select; Sheet 1 → Sheet 2, Sheet 3"
        for name in names[:shown]
    ]
