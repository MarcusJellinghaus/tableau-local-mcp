"""Worksheet tools and sheet names across worksheets, dashboards and stories.

Names are unique together, ignoring case. CLASH_TWB (``clash_workbook``) already holds
the clash the tools refuse to make: worksheet and dashboard "Sheet 1". Tools that work
on one of them must leave the other kind alone.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from pydantic import BaseModel, ValidationError
from sheet_name_clash import (
    CLASH_TWB,
    NAME,
    PLAIN_TWB,
    WINDOW_ORDERS,
    WORKSHEET_WINDOW_SHEET_1,
    cached_root,
    fill_name,
    only_window,
    target_action_workbook,
    window_list,
)

from tableau_local_mcp.tools.dashboards import (
    CreateDashboardInput,
    RemoveDashboardInput,
    RenameDashboardInput,
    tableau_create_dashboard,
    tableau_remove_dashboard,
    tableau_rename_dashboard,
)
from tableau_local_mcp.tools.worksheets_combo import (
    CreateComboChartInput,
    tableau_create_combo_chart,
)
from tableau_local_mcp.tools.worksheets_create import (
    CreateWorksheetInput,
    DuplicateWorksheetInput,
    tableau_create_worksheet,
    tableau_duplicate_worksheet,
)
from tableau_local_mcp.tools.worksheets_manage import (
    RemoveWorksheetInput,
    RenameWorksheetInput,
    tableau_remove_worksheet,
    tableau_rename_worksheet,
)
from tableau_local_mcp.workbook_io import _parse_workbook

# Tool, model and the fields besides filepath.
CREATE_TOOLS: dict[str, tuple[Callable[..., Any], type[BaseModel], dict[str, Any]]] = {
    "create": (
        tableau_create_worksheet,
        CreateWorksheetInput,
        {"worksheet_name": NAME, "rows": ["Amount"], "cols": ["Region"]},
    ),
    "combo": (
        tableau_create_combo_chart,
        CreateComboChartInput,
        {
            "worksheet_name": NAME,
            "dimensions": ["Region"],
            "measure_1": "Amount",
            "measure_2": "Amount",
        },
    ),
    "duplicate": (
        tableau_duplicate_worksheet,
        DuplicateWorksheetInput,
        {"source_worksheet": "Sheet 2", "new_name": NAME},
    ),
}


def _create(run_tool: Callable[..., str], tool_id: str, path: Path, name: str) -> str:
    """Run one of CREATE_TOOLS with the new sheet name ``name``."""
    tool, model, fields = CREATE_TOOLS[tool_id]
    return run_tool(tool, model, filepath=str(path), **fill_name(fields, name))


@pytest.mark.parametrize("tool_id", list(CREATE_TOOLS))
@pytest.mark.parametrize(
    ("name", "error"),
    [
        ("sheet 2", "Error: A worksheet named 'Sheet 2' already exists."),
        ("DASH", "Error: A dashboard named 'Dash' already exists."),
        ("story 1", "Error: A story named 'Story 1' already exists."),
    ],
)
def test_create_refuses_a_taken_name_in_any_case(
    run_tool: Callable[..., str],
    clash_workbook: Path,
    tool_id: str,
    name: str,
    error: str,
) -> None:
    before = etree.tostring(_parse_workbook(str(clash_workbook)).getroot())

    reply = _create(run_tool, tool_id, clash_workbook, name)

    assert reply == error
    assert etree.tostring(cached_root(clash_workbook)) == before


@pytest.mark.parametrize("tool_id", list(CREATE_TOOLS))
def test_create_strips_outer_spaces(
    run_tool: Callable[..., str], clash_workbook: Path, tool_id: str
) -> None:
    reply = _create(run_tool, tool_id, clash_workbook, " New ")
    assert not reply.startswith("Error"), reply

    names = [w.get("name") for w in cached_root(clash_workbook).iter("worksheet")]
    assert "New" in names
    assert ("worksheet", "New") in window_list(clash_workbook)
    assert all(n != " New " for _, n in window_list(clash_workbook))


@pytest.mark.parametrize("tool_id", list(CREATE_TOOLS))
def test_create_refuses_a_blank_name(
    run_tool: Callable[..., str], clash_workbook: Path, tool_id: str
) -> None:
    before = etree.tostring(_parse_workbook(str(clash_workbook)).getroot())
    try:
        reply = _create(run_tool, tool_id, clash_workbook, "   ")
    except ValidationError:
        pass
    else:
        assert reply.startswith("Error"), reply

    assert etree.tostring(cached_root(clash_workbook)) == before


def test_duplicate_copies_the_worksheet_window_only(
    run_tool: Callable[..., str], clash_workbook: Path
) -> None:
    _parse_workbook(str(clash_workbook))
    dash_window = etree.tostring(only_window(clash_workbook, "dashboard", "Sheet 1"))
    source_cards = only_window(clash_workbook, "worksheet", "Sheet 1").find("cards")
    assert source_cards is not None
    cards = etree.tostring(source_cards)

    reply = run_tool(
        tableau_duplicate_worksheet,
        DuplicateWorksheetInput,
        filepath=str(clash_workbook),
        source_worksheet="Sheet 1",
        new_name="Copy",
    )
    assert reply.startswith("✅"), reply

    copied_cards = only_window(clash_workbook, "worksheet", "Copy").find("cards")
    assert copied_cards is not None
    assert etree.tostring(copied_cards) == cards
    assert (
        etree.tostring(only_window(clash_workbook, "dashboard", "Sheet 1"))
        == dash_window
    )
    assert [n for _, n in window_list(clash_workbook)].count("Copy") == 1


# A filter action whose source and target mean dashboard "Sheet 1"
_DASHBOARD_ACTIONS = """
  <actions>
    <action caption='Filter 1' name='[Action1]'>
      <activation auto-clear='true' type='on-select' />
      <source dashboard='Sheet 1' type='sheet' worksheet='Sheet 1' />
      <command command='tsc:tsl-filter'>
        <param name='target' value='Sheet 1' />
      </command>
    </action>
  </actions>
  <worksheets>"""


def _rename(
    run_tool: Callable[..., str], path: Path, old_name: str, new_name: str
) -> str:
    """Run tableau_rename_worksheet."""
    return run_tool(
        tableau_rename_worksheet,
        RenameWorksheetInput,
        filepath=str(path),
        old_name=old_name,
        new_name=new_name,
    )


def _worksheet_names(path: Path) -> list[str | None]:
    """Names of the direct children of <worksheets> in the cached tree."""
    return [w.get("name") for w in cached_root(path).findall("./worksheets/worksheet")]


@pytest.mark.parametrize(
    ("new_name", "error"),
    [
        ("dash", "Error: A dashboard named 'Dash' already exists."),
        ("story 1", "Error: A story named 'Story 1' already exists."),
        ("SHEET 1", "Error: A worksheet named 'Sheet 1' already exists."),
    ],
)
def test_rename_refuses_a_taken_name_in_any_case(
    run_tool: Callable[..., str], clash_workbook: Path, new_name: str, error: str
) -> None:
    before = etree.tostring(_parse_workbook(str(clash_workbook)).getroot())

    assert _rename(run_tool, clash_workbook, "Sheet 2", new_name) == error
    assert etree.tostring(cached_root(clash_workbook)) == before


def test_rename_strips_the_new_name(
    run_tool: Callable[..., str], clash_workbook: Path
) -> None:
    reply = _rename(run_tool, clash_workbook, "Sheet 2", " Sheet 3 ")
    assert reply.startswith("Renamed worksheet"), reply

    assert "Sheet 3" in _worksheet_names(clash_workbook)
    assert ("worksheet", "Sheet 3") in window_list(clash_workbook)
    assert all(n != " Sheet 3 " for _, n in window_list(clash_workbook))


def test_rename_refuses_a_blank_name(
    run_tool: Callable[..., str], clash_workbook: Path
) -> None:
    before = etree.tostring(_parse_workbook(str(clash_workbook)).getroot())
    try:
        reply = _rename(run_tool, clash_workbook, "Sheet 2", "   ")
    except ValidationError:
        pass
    else:
        assert reply.startswith("Error"), reply

    assert etree.tostring(cached_root(clash_workbook)) == before


def test_rename_to_own_name_in_another_case(
    run_tool: Callable[..., str], clash_workbook: Path
) -> None:
    reply = _rename(run_tool, clash_workbook, "Sheet 2", "SHEET 2")
    assert reply.startswith("Renamed worksheet"), reply
    assert _worksheet_names(clash_workbook) == ["Sheet 1", "SHEET 2"]


def test_rename_leaves_the_dashboard_window_alone(
    run_tool: Callable[..., str], clash_workbook: Path
) -> None:
    _parse_workbook(str(clash_workbook))
    expected = [
        ("worksheet", "Renamed") if w == ("worksheet", "Sheet 1") else w
        for w in window_list(clash_workbook)
    ]

    reply = _rename(run_tool, clash_workbook, "Sheet 1", "Renamed")
    assert reply.startswith("Renamed worksheet"), reply

    assert window_list(clash_workbook) == expected
    names = [d.get("name") for d in cached_root(clash_workbook).iter("dashboard")]
    assert "Sheet 1" in names


def test_rename_leaves_a_window_without_class_alone(
    run_tool: Callable[..., str], write_twb: Callable[[str], Path]
) -> None:
    unclassed = (
        "\n    <window name='Sheet 1'>"
        "\n      <simple-id uuid='{A0000000-0000-4000-8000-000000000009}' />"
        "\n    </window>"
    )
    path = write_twb(
        PLAIN_TWB.replace(
            WORKSHEET_WINDOW_SHEET_1, WORKSHEET_WINDOW_SHEET_1 + unclassed
        )
    )

    reply = _rename(run_tool, path, "Sheet 1", "Renamed")
    assert reply.startswith("Renamed worksheet"), reply

    assert ("worksheet", "Renamed") in window_list(path)
    assert (None, "Sheet 1") in window_list(path)


@pytest.mark.parametrize("order", list(WINDOW_ORDERS))
def test_rename_leaves_action_refs_to_the_dashboard_alone(
    run_tool: Callable[..., str], write_twb: Callable[[str], Path], order: str
) -> None:
    xml = CLASH_TWB.replace("{sheet_1_windows}", WINDOW_ORDERS[order])
    path = write_twb(xml.replace("\n  <worksheets>", _DASHBOARD_ACTIONS, 1))

    reply = _rename(run_tool, path, "Sheet 1", "Renamed")
    assert reply.startswith("Renamed worksheet"), reply

    action = cached_root(path).find("./actions/action")
    assert action is not None
    source = action.find("source")
    assert source is not None
    assert source.get("worksheet") == "Renamed"
    assert source.get("dashboard") == "Sheet 1"
    target = action.find("command/param[@name='target']")
    assert target is not None
    assert target.get("value") == "Sheet 1"


def test_rename_finds_the_old_name_with_its_spaces(
    run_tool: Callable[..., str], write_twb: Callable[[str], Path]
) -> None:
    path = write_twb(PLAIN_TWB.replace("'Sheet 2'", "'Sheet 1 '"))

    reply = _rename(run_tool, path, "Sheet 1 ", "Other")
    assert reply.startswith("Renamed worksheet"), reply

    assert _worksheet_names(path) == ["Sheet 1", "Other"]


def test_rename_a_name_with_a_trailing_space(
    run_tool: Callable[..., str], write_twb: Callable[[str], Path]
) -> None:
    path = write_twb(PLAIN_TWB.replace("'Sheet 2'", "'Only '"))

    reply = _rename(run_tool, path, "Only ", "Only")
    assert reply.startswith("Renamed worksheet"), reply

    assert _worksheet_names(path) == ["Sheet 1", "Only"]
    assert ("worksheet", "Only") in window_list(path)


def test_rename_leaves_a_container_param_alone(
    run_tool: Callable[..., str], write_twb: Callable[[str], Path]
) -> None:
    path = write_twb(PLAIN_TWB)
    reply = run_tool(
        tableau_create_worksheet,
        CreateWorksheetInput,
        filepath=str(path),
        worksheet_name="vert",
        rows=["Amount"],
        cols=["Region"],
    )
    assert not reply.startswith("Error"), reply
    reply = run_tool(
        tableau_create_dashboard,
        CreateDashboardInput,
        filepath=str(path),
        dashboard_name="Vertical",
        layout="vertical",
        worksheets=[{"worksheet_name": "vert"}],
    )
    assert not reply.startswith("Error"), reply

    reply = _rename(run_tool, path, "vert", "Renamed")
    assert reply.startswith("Renamed worksheet"), reply

    zones = list(cached_root(path).iter("zone"))
    flows = [z for z in zones if z.get("type-v2") == "layout-flow"]
    assert [z.get("param") for z in flows] == ["vert"]
    assert "Renamed" in [z.get("name") for z in zones]


def test_rename_ignores_a_story_nested_worksheet(
    run_tool: Callable[..., str], write_twb: Callable[[str], Path]
) -> None:
    story = "<dashboard name='Story 1' type='storyboard'>"
    path = write_twb(
        PLAIN_TWB.replace(story, story + "\n      <worksheet name='Sheet 1' />")
    )

    reply = _rename(run_tool, path, "Sheet 1", "SHEET 1")
    assert reply.startswith("Renamed worksheet"), reply

    assert _worksheet_names(path) == ["SHEET 1", "Sheet 2"]


def _remove(run_tool: Callable[..., str], path: Path, name: str) -> str:
    """Run tableau_remove_worksheet."""
    return run_tool(
        tableau_remove_worksheet,
        RemoveWorksheetInput,
        filepath=str(path),
        worksheet_name=name,
    )


def test_remove_leaves_the_dashboard_window_alone(
    run_tool: Callable[..., str], clash_workbook: Path
) -> None:
    reply = _remove(run_tool, clash_workbook, "Sheet 1")
    assert reply.startswith("Removed worksheet"), reply

    assert ("worksheet", "Sheet 1") not in window_list(clash_workbook)
    assert ("dashboard", "Sheet 1") in window_list(clash_workbook)
    names = [d.get("name") for d in cached_root(clash_workbook).iter("dashboard")]
    assert "Sheet 1" in names


def test_remove_leaves_a_window_without_class_alone(
    run_tool: Callable[..., str], write_twb: Callable[[str], Path]
) -> None:
    # Before the worksheet's window, so a match by name alone would take it
    unclassed = (
        "\n    <window name='Sheet 1'>"
        "\n      <simple-id uuid='{A0000000-0000-4000-8000-000000000009}' />"
        "\n    </window>"
    )
    path = write_twb(
        PLAIN_TWB.replace(
            WORKSHEET_WINDOW_SHEET_1, unclassed + WORKSHEET_WINDOW_SHEET_1
        )
    )

    reply = _remove(run_tool, path, "Sheet 1")
    assert reply.startswith("Removed worksheet"), reply

    assert ("worksheet", "Sheet 1") not in window_list(path)
    assert (None, "Sheet 1") in window_list(path)


def _assert_own_windows(path: Path) -> None:
    """Each worksheet and dashboard has exactly one window of its own class."""
    root = cached_root(path)
    sheets = [
        ("worksheet", w.get("name")) for w in root.findall("./worksheets/worksheet")
    ]
    sheets += [
        ("dashboard", d.get("name")) for d in root.findall("./dashboards/dashboard")
    ]
    windows = window_list(path)
    for sheet in sheets:
        assert windows.count(sheet) == 1, (sheet, windows)


def _rename_dashboard(
    run_tool: Callable[..., str], path: Path, old_name: str, new_name: str
) -> str:
    """Run tableau_rename_dashboard."""
    return run_tool(
        tableau_rename_dashboard,
        RenameDashboardInput,
        filepath=str(path),
        old_name=old_name,
        new_name=new_name,
    )


def _remove_dashboard(run_tool: Callable[..., str], path: Path, name: str) -> str:
    """Run tableau_remove_dashboard."""
    return run_tool(
        tableau_remove_dashboard,
        RemoveDashboardInput,
        filepath=str(path),
        dashboard_name=name,
    )


def test_remove_dashboard_leaves_the_worksheet_window_alone(
    run_tool: Callable[..., str], clash_workbook: Path
) -> None:
    _parse_workbook(str(clash_workbook))
    worksheet_window = etree.tostring(
        only_window(clash_workbook, "worksheet", "Sheet 1")
    )

    reply = _remove_dashboard(run_tool, clash_workbook, "Sheet 1")
    assert reply.startswith("Removed dashboard"), reply

    assert (
        etree.tostring(only_window(clash_workbook, "worksheet", "Sheet 1"))
        == worksheet_window
    )
    assert ("dashboard", "Sheet 1") not in window_list(clash_workbook)
    assert "Sheet 1" in _worksheet_names(clash_workbook)
    _assert_own_windows(clash_workbook)


def test_rename_dashboard_leaves_the_worksheet_window_alone(
    run_tool: Callable[..., str], clash_workbook: Path
) -> None:
    _parse_workbook(str(clash_workbook))
    expected = [
        ("dashboard", "Board") if w == ("dashboard", "Sheet 1") else w
        for w in window_list(clash_workbook)
    ]

    reply = _rename_dashboard(run_tool, clash_workbook, "Sheet 1", "Board")
    assert reply.startswith("Renamed dashboard"), reply

    assert window_list(clash_workbook) == expected
    assert ("worksheet", "Sheet 1") in window_list(clash_workbook)
    assert ("dashboard", "Board") in window_list(clash_workbook)
    assert "Sheet 1" in _worksheet_names(clash_workbook)
    _assert_own_windows(clash_workbook)


# Before the dashboard's window, so a match by name alone would take it
_UNCLASSED_DASH = (
    "\n    <window name='Dash'>"
    "\n      <simple-id uuid='{A0000000-0000-4000-8000-000000000009}' />"
    "\n    </window>"
)
_DASH_WINDOW = "\n    <window class='dashboard' name='Dash'>"


def _unclassed_dash_workbook(write_twb: Callable[[str], Path]) -> Path:
    """PLAIN_TWB with a window without class named "Dash" before the dashboard's."""
    assert PLAIN_TWB.count(_DASH_WINDOW) == 1
    return write_twb(PLAIN_TWB.replace(_DASH_WINDOW, _UNCLASSED_DASH + _DASH_WINDOW))


def test_rename_dashboard_leaves_a_window_without_class_alone(
    run_tool: Callable[..., str], write_twb: Callable[[str], Path]
) -> None:
    path = _unclassed_dash_workbook(write_twb)

    reply = _rename_dashboard(run_tool, path, "Dash", "Renamed")
    assert reply.startswith("Renamed dashboard"), reply

    assert (None, "Dash") in window_list(path)
    assert ("dashboard", "Renamed") in window_list(path)
    _assert_own_windows(path)


def test_remove_dashboard_leaves_a_window_without_class_alone(
    run_tool: Callable[..., str], write_twb: Callable[[str], Path]
) -> None:
    path = _unclassed_dash_workbook(write_twb)

    reply = _remove_dashboard(run_tool, path, "Dash")
    assert reply.startswith("Removed dashboard"), reply

    assert (None, "Dash") in window_list(path)
    assert ("dashboard", "Dash") not in window_list(path)
    _assert_own_windows(path)


@pytest.mark.parametrize("order", list(WINDOW_ORDERS))
def test_rename_dashboard_renames_an_action_target(
    run_tool: Callable[..., str], write_twb: Callable[[str], Path], order: str
) -> None:
    path = target_action_workbook(write_twb, order)

    reply = _rename_dashboard(run_tool, path, "Sheet 1", "Board")
    assert reply.startswith("Renamed dashboard"), reply

    action = cached_root(path).find("./actions/action")
    assert action is not None
    target = action.find("command/param[@name='target']")
    assert target is not None
    assert target.get("value") == "Board"
    source = action.find("source")
    assert source is not None
    assert source.get("dashboard") == "Dash"
    assert source.get("worksheet") == "Sheet 2"
    _assert_own_windows(path)


@pytest.mark.parametrize("order", list(WINDOW_ORDERS))
def test_remove_dashboard_removes_an_action_with_its_target(
    run_tool: Callable[..., str], write_twb: Callable[[str], Path], order: str
) -> None:
    path = target_action_workbook(write_twb, order)

    reply = _remove_dashboard(run_tool, path, "Sheet 1")
    assert reply.startswith("Removed dashboard"), reply

    assert cached_root(path).find("./actions/action") is None
    assert ("worksheet", "Sheet 1") in window_list(path)
    _assert_own_windows(path)


@pytest.mark.parametrize("order", list(WINDOW_ORDERS))
def test_remove_leaves_an_action_target_of_the_dashboard_alone(
    run_tool: Callable[..., str], write_twb: Callable[[str], Path], order: str
) -> None:
    path = target_action_workbook(write_twb, order)
    action = _parse_workbook(str(path)).getroot().find("./actions/action")
    assert action is not None
    before = etree.tostring(action)

    reply = _remove(run_tool, path, "Sheet 1")
    assert reply.startswith("Removed worksheet"), reply

    after = cached_root(path).find("./actions/action")
    assert after is not None
    assert etree.tostring(after) == before
    assert ("dashboard", "Sheet 1") in window_list(path)
