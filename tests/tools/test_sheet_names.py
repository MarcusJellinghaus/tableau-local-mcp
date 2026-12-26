"""Sheet names across worksheets, dashboards and stories: unique together, ignoring case.

CLASH_TWB already holds the clash the tools refuse to make: worksheet and dashboard
"Sheet 1". Tools that work on one of them must leave the other kind alone.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from pydantic import BaseModel, ValidationError

from tableau_local_mcp import state
from tableau_local_mcp.tools.dashboards import (
    CreateDashboardInput,
    tableau_create_dashboard,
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
from tableau_local_mcp.workbook_io import _check_path, _parse_workbook

_WORKSHEET_BODY = """
      <table>
        <view>
          <datasources />
          <aggregation value='true' />
        </view>
        <style />
        <panes>
          <pane selection-relaxation-option='selection-relaxation-disallow'>
            <view><breakdown value='auto' /></view>
            <mark class='Automatic' />
          </pane>
        </panes>
        <rows />
        <cols />
      </table>"""

_DASHBOARD_BODY = """
      <style />
      <size maxheight='800' maxwidth='1000' minheight='800' minwidth='1000' />
      <zones>
        <zone h='100000' id='1' name='Sheet 2' w='100000' x='0' y='0' />
      </zones>"""

_WORKSHEET_WINDOW_SHEET_1 = """
    <window class='worksheet' name='Sheet 1'>
      <cards>
        <edge name='left'>
          <strip size='234'>
            <card type='pages' />
            <card type='filters' />
            <card type='marks' />
          </strip>
        </edge>
        <edge name='top'>
          <strip size='2147483647'><card type='columns' /></strip>
          <strip size='2147483647'><card type='rows' /></strip>
        </edge>
      </cards>
      <simple-id uuid='{A0000000-0000-4000-8000-000000000003}' />
    </window>"""

_DASHBOARD_WINDOW_SHEET_1 = """
    <window class='dashboard' name='Sheet 1'>
      <viewpoints><viewpoint name='Sheet 2' /></viewpoints>
      <active id='-1' />
      <simple-id uuid='{A0000000-0000-4000-8000-000000000004}' />
    </window>"""

# A 26.3 workbook in which worksheet "Sheet 1" and dashboard "Sheet 1" share a name.
# "{sheet_1_windows}" is replaced by the two "Sheet 1" windows in either order.
CLASH_TWB = f"""<?xml version='1.0' encoding='utf-8'?>
<workbook original-version='26.3' source-build='0.0.0 (0000.0.0.0)' source-platform='win' version='26.3' xmlns:user='http://www.tableausoftware.com/xml/user'>
  <document-format-change-manifest>
    <ManifestByVersion />
  </document-format-change-manifest>
  <datasources>
    <datasource caption='Sales' inline='true' name='federated.sales' version='26.3'>
      <column caption='Amount' datatype='real' name='[Amount]' role='measure' type='quantitative' />
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
      <column caption='Order Date' datatype='date' name='[Order Date]' role='dimension' type='ordinal' />
    </datasource>
  </datasources>
  <worksheets>
    <worksheet name='Sheet 1'>{_WORKSHEET_BODY}
      <simple-id uuid='{{B0000000-0000-4000-8000-000000000001}}' />
    </worksheet>
    <worksheet name='Sheet 2'>{_WORKSHEET_BODY}
      <simple-id uuid='{{B0000000-0000-4000-8000-000000000002}}' />
    </worksheet>
  </worksheets>
  <dashboards>
    <dashboard name='Sheet 1'>{_DASHBOARD_BODY}
      <simple-id uuid='{{B0000000-0000-4000-8000-000000000003}}' />
    </dashboard>
    <dashboard name='Dash'>{_DASHBOARD_BODY}
      <simple-id uuid='{{B0000000-0000-4000-8000-000000000004}}' />
    </dashboard>
    <dashboard name='Story 1' type='storyboard'>
      <style />
      <size maxheight='964' maxwidth='1016' minheight='964' minwidth='1016' />
      <zones />
      <simple-id uuid='{{B0000000-0000-4000-8000-000000000005}}' />
    </dashboard>
  </dashboards>
  <windows>{{sheet_1_windows}}
    <window class='worksheet' name='Sheet 2'>
      <simple-id uuid='{{A0000000-0000-4000-8000-000000000001}}' />
    </window>
    <window class='dashboard' name='Dash'>
      <viewpoints><viewpoint name='Sheet 2' /></viewpoints>
      <active id='-1' />
      <simple-id uuid='{{A0000000-0000-4000-8000-000000000002}}' />
    </window>
    <window class='dashboard' name='Story 1'>
      <active id='-1' />
      <simple-id uuid='{{A0000000-0000-4000-8000-000000000005}}' />
    </window>
  </windows>
</workbook>
"""

_WINDOW_ORDERS = {
    "worksheet-first": _WORKSHEET_WINDOW_SHEET_1 + _DASHBOARD_WINDOW_SHEET_1,
    "dashboard-first": _DASHBOARD_WINDOW_SHEET_1 + _WORKSHEET_WINDOW_SHEET_1,
}


@pytest.fixture(params=list(_WINDOW_ORDERS))
def clash_workbook(
    request: pytest.FixtureRequest, write_twb: Callable[[str], Path]
) -> Path:
    """CLASH_TWB with the two "Sheet 1" windows in either order."""
    windows = _WINDOW_ORDERS[request.param]
    return write_twb(CLASH_TWB.replace("{sheet_1_windows}", windows))


def _root(path: Path) -> etree._Element:
    """The cached tree's root."""
    return state.context.workbooks[_check_path(str(path))].getroot()


def _windows(path: Path) -> list[tuple[str | None, str | None]]:
    """(class, name) of each window in the cached tree, in order."""
    return [(w.get("class"), w.get("name")) for w in _root(path).iter("window")]


def _window(path: Path, cls: str, name: str) -> etree._Element:
    """The cached tree's only window of that class and name."""
    found = [
        w
        for w in _root(path).findall("./windows/window")
        if w.get("class") == cls and w.get("name") == name
    ]
    assert len(found) == 1, found
    return found[0]


# Tool, model and the fields besides filepath; NAME is replaced by the new sheet name.
NAME = object()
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
    filled = {k: name if v is NAME else v for k, v in fields.items()}
    return run_tool(tool, model, filepath=str(path), **filled)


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
    assert etree.tostring(_root(clash_workbook)) == before


@pytest.mark.parametrize("tool_id", list(CREATE_TOOLS))
def test_create_strips_outer_spaces(
    run_tool: Callable[..., str], clash_workbook: Path, tool_id: str
) -> None:
    reply = _create(run_tool, tool_id, clash_workbook, " New ")
    assert not reply.startswith("Error"), reply

    names = [w.get("name") for w in _root(clash_workbook).iter("worksheet")]
    assert "New" in names
    assert ("worksheet", "New") in _windows(clash_workbook)
    assert all(n != " New " for _, n in _windows(clash_workbook))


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

    assert etree.tostring(_root(clash_workbook)) == before


def test_duplicate_copies_the_worksheet_window_only(
    run_tool: Callable[..., str], clash_workbook: Path
) -> None:
    _parse_workbook(str(clash_workbook))
    dash_window = etree.tostring(_window(clash_workbook, "dashboard", "Sheet 1"))
    source_cards = _window(clash_workbook, "worksheet", "Sheet 1").find("cards")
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

    copied_cards = _window(clash_workbook, "worksheet", "Copy").find("cards")
    assert copied_cards is not None
    assert etree.tostring(copied_cards) == cards
    assert (
        etree.tostring(_window(clash_workbook, "dashboard", "Sheet 1")) == dash_window
    )
    assert [n for _, n in _windows(clash_workbook)].count("Copy") == 1


# CLASH_TWB without the clash: the dashboard first called "Sheet 1" is called "Board".
PLAIN_TWB = CLASH_TWB.replace(
    "{sheet_1_windows}",
    _WORKSHEET_WINDOW_SHEET_1
    + _DASHBOARD_WINDOW_SHEET_1.replace("'Sheet 1'", "'Board'"),
).replace("<dashboard name='Sheet 1'>", "<dashboard name='Board'>")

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
    return [w.get("name") for w in _root(path).findall("./worksheets/worksheet")]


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
    assert etree.tostring(_root(clash_workbook)) == before


def test_rename_strips_the_new_name(
    run_tool: Callable[..., str], clash_workbook: Path
) -> None:
    reply = _rename(run_tool, clash_workbook, "Sheet 2", " Sheet 3 ")
    assert reply.startswith("Successfully"), reply

    assert "Sheet 3" in _worksheet_names(clash_workbook)
    assert ("worksheet", "Sheet 3") in _windows(clash_workbook)
    assert all(n != " Sheet 3 " for _, n in _windows(clash_workbook))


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

    assert etree.tostring(_root(clash_workbook)) == before


def test_rename_to_own_name_in_another_case(
    run_tool: Callable[..., str], clash_workbook: Path
) -> None:
    reply = _rename(run_tool, clash_workbook, "Sheet 2", "SHEET 2")
    assert reply.startswith("Successfully"), reply
    assert _worksheet_names(clash_workbook) == ["Sheet 1", "SHEET 2"]


def test_rename_leaves_the_dashboard_window_alone(
    run_tool: Callable[..., str], clash_workbook: Path
) -> None:
    _parse_workbook(str(clash_workbook))
    expected = [
        ("worksheet", "Renamed") if w == ("worksheet", "Sheet 1") else w
        for w in _windows(clash_workbook)
    ]

    reply = _rename(run_tool, clash_workbook, "Sheet 1", "Renamed")
    assert reply.startswith("Successfully"), reply

    assert _windows(clash_workbook) == expected
    names = [d.get("name") for d in _root(clash_workbook).iter("dashboard")]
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
            _WORKSHEET_WINDOW_SHEET_1, _WORKSHEET_WINDOW_SHEET_1 + unclassed
        )
    )

    reply = _rename(run_tool, path, "Sheet 1", "Renamed")
    assert reply.startswith("Successfully"), reply

    assert ("worksheet", "Renamed") in _windows(path)
    assert (None, "Sheet 1") in _windows(path)


@pytest.mark.parametrize("order", list(_WINDOW_ORDERS))
def test_rename_leaves_action_refs_to_the_dashboard_alone(
    run_tool: Callable[..., str], write_twb: Callable[[str], Path], order: str
) -> None:
    xml = CLASH_TWB.replace("{sheet_1_windows}", _WINDOW_ORDERS[order])
    path = write_twb(xml.replace("\n  <worksheets>", _DASHBOARD_ACTIONS, 1))

    reply = _rename(run_tool, path, "Sheet 1", "Renamed")
    assert reply.startswith("Successfully"), reply

    action = _root(path).find("./actions/action")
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
    assert reply.startswith("Successfully"), reply

    assert _worksheet_names(path) == ["Sheet 1", "Other"]


def test_rename_a_name_with_a_trailing_space(
    run_tool: Callable[..., str], write_twb: Callable[[str], Path]
) -> None:
    path = write_twb(PLAIN_TWB.replace("'Sheet 2'", "'Only '"))

    reply = _rename(run_tool, path, "Only ", "Only")
    assert reply.startswith("Successfully"), reply

    assert _worksheet_names(path) == ["Sheet 1", "Only"]
    assert ("worksheet", "Only") in _windows(path)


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
    assert reply.startswith("Successfully"), reply

    flows = [z for z in _root(path).iter("zone") if z.get("type-v2") == "layout-flow"]
    assert [z.get("param") for z in flows] == ["vert"]
    assert "Renamed" in [z.get("name") for z in _root(path).iter("zone")]


def test_rename_ignores_a_story_nested_worksheet(
    run_tool: Callable[..., str], write_twb: Callable[[str], Path]
) -> None:
    story = "<dashboard name='Story 1' type='storyboard'>"
    path = write_twb(
        PLAIN_TWB.replace(story, story + "\n      <worksheet name='Sheet 1' />")
    )

    reply = _rename(run_tool, path, "Sheet 1", "SHEET 1")
    assert reply.startswith("Successfully"), reply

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
    assert reply.startswith("✅"), reply

    assert ("worksheet", "Sheet 1") not in _windows(clash_workbook)
    assert ("dashboard", "Sheet 1") in _windows(clash_workbook)
    names = [d.get("name") for d in _root(clash_workbook).iter("dashboard")]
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
            _WORKSHEET_WINDOW_SHEET_1, unclassed + _WORKSHEET_WINDOW_SHEET_1
        )
    )

    reply = _remove(run_tool, path, "Sheet 1")
    assert reply.startswith("✅"), reply

    assert ("worksheet", "Sheet 1") not in _windows(path)
    assert (None, "Sheet 1") in _windows(path)
