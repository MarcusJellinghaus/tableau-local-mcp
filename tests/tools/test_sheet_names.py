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
