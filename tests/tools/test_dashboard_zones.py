"""Dashboard zones as the dashboard tools read them: kinds, ids and positions."""

from collections.abc import Callable
from pathlib import Path

import pytest

from tableau_local_mcp.tools.analysis_visuals import (
    AnalyzeVisualsInput,
    tableau_analyze_visuals,
)
from tableau_local_mcp.tools.dashboard_layout import (
    SetDashboardLayoutInput,
    tableau_set_dashboard_layout,
)
from tableau_local_mcp.tools.dashboards import (
    ListDashboardsInput,
    tableau_list_dashboards,
)

_DS = "federated.region_data"

_TWB = f"""<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource caption='Orders' name='{_DS}'>
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
    </datasource>
  </datasources>
  <worksheets>
    <worksheet name='Sheet 1'>
      <table>
        <view>
          <datasources>
            <datasource caption='Orders' name='{_DS}' />
          </datasources>
        </view>
        <rows>[{_DS}].[none:Region:nk]</rows>
        <cols />
      </table>
    </worksheet>
  </worksheets>
  <dashboards>
    <dashboard name='D'>
      <size maxheight='900' maxwidth='1200' minheight='900' minwidth='1200' />
      <zones>
        <zone h='100000' id='2' type-v2='layout-basic' w='100000' x='0' y='0'>
          <zone h='100000' id='3' name='Sheet 1' type-v2='visual' w='80000' x='0' y='0' />
          <zone h='100000' id='4' name='Sheet 1' param='[{_DS}].[none:Region:nk]' type='filter' w='20000' x='80000' y='0' />
        </zone>
      </zones>
    </dashboard>
  </dashboards>
</workbook>
"""


def test_list_dashboards_counts_visual_zones_not_old_filter_zones(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_TWB)
    reply = run_tool(tableau_list_dashboards, ListDashboardsInput, filepath=str(path))
    assert "- **D** (1200×900, 1 worksheet zones, 3 total zones)" in reply, reply


_ZONES_TWB = f"""<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource hasconnection='false' inline='true' name='Parameters' version='18.1'>
      <column caption='Top N' datatype='integer' name='[Parameter 1]' param-domain-type='range' role='measure' type='quantitative' value='5'>
        <calculation class='tableau' formula='5' />
      </column>
    </datasource>
    <datasource caption='Orders' name='{_DS}'>
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
    </datasource>
  </datasources>
  <actions>
    <action caption='Filter' name='[Action1_A]'>
      <activation auto-clear='true' type='on-select' />
      <source dashboard='D' type='sheet' worksheet='Sheet 1' />
      <command command='tsc:tsl-filter'>
        <param name='target' value='D' />
      </command>
    </action>
  </actions>
  <worksheets>
    <worksheet name='Sheet 1'>
      <table>
        <view>
          <datasources>
            <datasource caption='Orders' name='{_DS}' />
          </datasources>
          <filter class='categorical' column='[{_DS}].[none:Region:nk]' />
        </view>
        <rows>[{_DS}].[none:Region:nk]</rows>
        <cols />
      </table>
    </worksheet>
    <worksheet name='Sheet 2'>
      <table>
        <view>
          <datasources>
            <datasource caption='Orders' name='{_DS}' />
          </datasources>
        </view>
        <rows />
        <cols>[{_DS}].[none:Region:nk]</cols>
      </table>
    </worksheet>
  </worksheets>
  <dashboards>
    <dashboard name='D'>
      <layout-options>
        <title><formatted-text><run>My heading</run></formatted-text></title>
      </layout-options>
      <size maxheight='900' maxwidth='1200' minheight='900' minwidth='1200' sizing-mode='fixed' />
      <zones>
        <zone h='20000' id='3' name='Sheet 1' param='[{_DS}].[none:Region:nk]' type-v2='filter' w='20000' x='80000' y='0' />
        <zone h='100000' id='4' type-v2='layout-basic' w='80000' x='0' y='0'>
          <zone h='6000' id='5' type-v2='title' w='80000' x='0' y='0' />
          <zone h='80000' id='6' name='Sheet 1' type-v2='visual' w='80000' x='0' y='6000' />
          <zone h='14000' id='7' type-v2='text' w='80000' x='0' y='86000'>
            <formatted-text><run>Line oneÆ&#10;line two</run></formatted-text>
          </zone>
        </zone>
        <zone h='10000' id='8' param='[Parameters].[Parameter 1]' type-v2='paramctrl' w='20000' x='80000' y='20000' />
        <zone h='10000' id='9' name='Sheet 1' type-v2='color' w='20000' x='80000' y='30000' />
        <zone h='10000' id='10' type-v2='mystery' w='20000' x='80000' y='40000' />
        <zone h='10000' id='11' type='empty' w='20000' x='80000' y='50000' />
        <zone h='10000' hidden='true' id='12' name='Sheet 2' type-v2='visual' w='20000' x='80000' y='60000' />
      </zones>
      <devicelayouts>
        <devicelayout auto-generated='true' name='Phone'>
          <zones>
            <zone h='100000' id='20' type-v2='layout-basic' w='100000' x='0' y='0'>
              <zone h='50000' id='21' name='Sheet 1' type-v2='visual' w='100000' x='0' y='0' />
            </zone>
          </zones>
        </devicelayout>
      </devicelayouts>
    </dashboard>
    <dashboard name='Auto'>
      <zones>
        <zone h='100000' id='1' name='Sheet 2' type-v2='visual' w='100000' x='0' y='0' />
      </zones>
    </dashboard>
    <dashboard name='Range'>
      <size maxwidth='1000' minwidth='500' sizing-mode='range' />
    </dashboard>
    <dashboard name='Story 1' type='storyboard'>
      <size maxheight='964' maxwidth='1016' minheight='964' minwidth='1016' sizing-mode='fixed' />
      <zones>
        <zone h='100000' id='1' type-v2='flipboard' w='100000' x='0' y='0'>
          <flipboard active-id='1'>
            <story-points>
              <story-point captured-sheet='Sheet 1' id='1'>
                <worksheet name='Story Sheet' />
                <dashboard name='Story Dash' />
              </story-point>
            </story-points>
          </flipboard>
        </zone>
      </zones>
    </dashboard>
    <dashboard name=' Spaced ' />
    <dashboard name='Sales' />
    <dashboard name='sales' />
  </dashboards>
</workbook>
"""

_D_BLOCK = """\
D 1200×900, also has a Phone layout (2 zones, not shown), zones id kind name x,y w×h (100000 = full width/height):
3 filter Region of Sheet 1 80000,0 20000×20000
4 container 0,0 80000×100000
  5 title "My heading" 0,0 80000×6000
  6 worksheet Sheet 1 0,6000 80000×80000
  7 text "Line one line two" 0,86000 80000×14000
8 parameter Top N 80000,20000 20000×10000
9 color-legend Sheet 1 80000,30000 20000×10000
10 mystery 80000,40000 20000×10000
11 blank 80000,50000 20000×10000
12 worksheet Sheet 2 80000,60000 20000×10000 hidden"""


@pytest.fixture
def zones_workbook(write_twb: Callable[[str], Path]) -> Path:
    """The workbook of _ZONES_TWB on disk."""
    return write_twb(_ZONES_TWB)


def _analyze(run_tool: Callable[..., str], path: Path, **names: str) -> str:
    """Run tableau_analyze_visuals on path with the names given.

    Returns:
        The tool's reply.
    """
    return run_tool(
        tableau_analyze_visuals, AnalyzeVisualsInput, filepath=str(path), **names
    )


def test_dashboard_name_shows_only_its_zone_block(
    zones_workbook: Path, run_tool: Callable[..., str]
) -> None:
    reply = _analyze(run_tool, zones_workbook, dashboard_name="D")

    assert "## Dashboards (1)\n\n" in reply, reply
    assert reply.split("## Dashboards (1)\n\n", 1)[1].strip() == _D_BLOCK
    assert "## Worksheets" not in reply
    assert "## Actions" not in reply


def test_zone_id_of_the_reply_works_in_set_dashboard_layout(
    zones_workbook: Path, run_tool: Callable[..., str]
) -> None:
    reply = _analyze(run_tool, zones_workbook, dashboard_name="D")
    line = next(
        ln for ln in reply.splitlines() if ln.strip().endswith("0,6000 80000×80000")
    )
    zone_id = line.split()[0]

    moved = run_tool(
        tableau_set_dashboard_layout,
        SetDashboardLayoutInput,
        filepath=str(zones_workbook),
        dashboard_name="D",
        zone_id=zone_id,
        x=1000,
    )

    assert moved.startswith("✅"), moved
    reply = _analyze(run_tool, zones_workbook, dashboard_name="D")
    assert f"\n  {zone_id} worksheet Sheet 1 1000,6000 80000×80000\n" in reply, reply


def test_worksheet_name_shows_only_that_worksheet(
    zones_workbook: Path, run_tool: Callable[..., str]
) -> None:
    reply = _analyze(run_tool, zones_workbook, worksheet_name="Sheet 2")

    assert "## Worksheets (1)" in reply, reply
    assert "### 📊 Sheet 2" in reply
    assert "Sheet 1" not in reply
    assert "## Dashboards" not in reply
    assert "## Actions" not in reply


def test_both_names_show_both_without_actions(
    zones_workbook: Path, run_tool: Callable[..., str]
) -> None:
    reply = _analyze(
        run_tool, zones_workbook, worksheet_name="Sheet 2", dashboard_name="D"
    )

    assert "## Worksheets (1)" in reply, reply
    assert "### 📊 Sheet 2" in reply
    assert "## Dashboards (1)" in reply
    assert _D_BLOCK in reply
    assert "## Actions" not in reply


def test_no_name_shows_overview_lines_and_actions(
    zones_workbook: Path, run_tool: Callable[..., str]
) -> None:
    reply = _analyze(run_tool, zones_workbook)

    assert "## Worksheets (2)" in reply, reply
    assert "## Dashboards (7)" in reply
    assert "Story Sheet" not in reply
    assert "Story Dash" not in reply
    lines = reply.splitlines()
    assert "D 1200×900, 10 zones, 2 sheets" in lines
    assert "Auto automatic, 1 zones, 1 sheets" in lines
    assert "Range 500-1000 × any, 0 zones, 0 sheets" in lines
    assert "Story 1 (story) 1016×964, 1 zones, 0 sheets" in lines
    assert (
        "Call again with dashboard_name to list a dashboard's zones"
        " with ids and positions."
    ) in lines
    assert "## Actions (1)" in reply
    assert "zones id kind name" not in reply


def test_story_name_shows_its_own_zone_block(
    zones_workbook: Path, run_tool: Callable[..., str]
) -> None:
    reply = _analyze(run_tool, zones_workbook, dashboard_name="Story 1")

    block = reply.split("## Dashboards (1)\n\n", 1)[1].strip()
    assert block.startswith("Story 1 (story) "), reply
    assert block.splitlines()[1:] == ["1 flipboard 0,0 100000×100000"]


@pytest.mark.parametrize(
    ("called", "headers"),
    [
        ("d", ["D 1200×900"]),
        ("Spaced", [" Spaced  automatic"]),
        ("sales", ["sales automatic"]),
        ("SALES", ["Sales automatic", "sales automatic"]),
    ],
    ids=["case_insensitive", "outer_spaces", "exact_first", "all_case_matches"],
)
def test_dashboard_name_matching(
    zones_workbook: Path,
    run_tool: Callable[..., str],
    called: str,
    headers: list[str],
) -> None:
    reply = _analyze(run_tool, zones_workbook, dashboard_name=called)

    assert f"## Dashboards ({len(headers)})" in reply, reply
    shown = [ln for ln in reply.splitlines() if "zones id kind name" in ln]
    assert [ln.split(",", 1)[0] for ln in shown] == headers


@pytest.mark.parametrize(
    ("field", "message"),
    [
        (
            "worksheet_name",
            "Error: Worksheet 'Nope' not found. Available: Sheet 1, Sheet 2",
        ),
        (
            "dashboard_name",
            "Error: Dashboard 'Nope' not found. Available: D, Auto, Range, Story 1,",
        ),
    ],
)
def test_unknown_name_lists_the_available_ones(
    zones_workbook: Path, run_tool: Callable[..., str], field: str, message: str
) -> None:
    reply = _analyze(run_tool, zones_workbook, **{field: "Nope"})

    assert reply.startswith(message), reply
