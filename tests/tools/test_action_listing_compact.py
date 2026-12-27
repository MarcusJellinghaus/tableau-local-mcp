"""tableau_list_actions: one plain line per action."""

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

    assert removed.startswith(f"Removed action '{name}'"), removed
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
