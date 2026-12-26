"""A workbook in which a worksheet and a dashboard share a name, and helpers to read it.

CLASH_TWB holds the clash the tools refuse to make: worksheet and dashboard "Sheet 1".
Tools that work on one of them must leave the other kind alone.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Any

from lxml import etree

from tableau_local_mcp import state
from tableau_local_mcp.workbook_io import _check_path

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

WORKSHEET_WINDOW_SHEET_1 = """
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

DASHBOARD_WINDOW_SHEET_1 = """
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

WINDOW_ORDERS = {
    "worksheet-first": WORKSHEET_WINDOW_SHEET_1 + DASHBOARD_WINDOW_SHEET_1,
    "dashboard-first": DASHBOARD_WINDOW_SHEET_1 + WORKSHEET_WINDOW_SHEET_1,
}

# CLASH_TWB without the clash: the dashboard first called "Sheet 1" is called "Board".
PLAIN_TWB = CLASH_TWB.replace(
    "{sheet_1_windows}",
    WORKSHEET_WINDOW_SHEET_1 + DASHBOARD_WINDOW_SHEET_1.replace("'Sheet 1'", "'Board'"),
).replace("<dashboard name='Sheet 1'>", "<dashboard name='Board'>")

# A filter action from dashboard "Dash" whose only reference to "Sheet 1" is its target
_TARGET_ACTIONS = """
  <actions>
    <action caption='Filter 1' name='[Action1]'>
      <activation auto-clear='true' type='on-select' />
      <source dashboard='Dash' type='sheet' worksheet='Sheet 2' />
      <command command='tsc:tsl-filter'>
        <param name='target' value='Sheet 1' />
      </command>
    </action>
  </actions>
  <worksheets>"""


def target_action_workbook(write_twb: Callable[[str], Path], order: str) -> Path:
    """CLASH_TWB in window order ``order`` with the action of _TARGET_ACTIONS.

    Returns:
        The path ``write_twb`` wrote the workbook to.
    """
    xml = CLASH_TWB.replace("{sheet_1_windows}", WINDOW_ORDERS[order])
    return write_twb(xml.replace("\n  <worksheets>", _TARGET_ACTIONS, 1))


# Stands for the new sheet name in a tool's fields; see fill_name.
NAME = object()


def fill_name(fields: dict[str, Any], name: str) -> dict[str, Any]:
    """``fields`` with each NAME replaced by ``name``.

    Returns:
        A new dict of the fields.
    """
    return {k: name if v is NAME else v for k, v in fields.items()}


def cached_root(path: Path) -> etree._Element:
    """The cached tree's root.

    Returns:
        The root element of the workbook cached for ``path``.
    """
    return state.context.workbooks[_check_path(str(path))].getroot()


def window_list(path: Path) -> list[tuple[str | None, str | None]]:
    """(class, name) of each window in the cached tree, in order.

    Returns:
        One (class, name) pair per window.
    """
    return [(w.get("class"), w.get("name")) for w in cached_root(path).iter("window")]


def only_window(path: Path, cls: str, name: str) -> etree._Element:
    """The cached tree's only window of that class and name.

    Returns:
        The ``<window>`` element.
    """
    found = [
        w
        for w in cached_root(path).findall("./windows/window")
        if w.get("class") == cls and w.get("name") == name
    ]
    assert len(found) == 1, found
    return found[0]
