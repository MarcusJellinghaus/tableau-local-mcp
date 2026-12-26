"""Dashboard zones as the dashboard tools read them: kinds, ids and positions."""

from collections.abc import Callable
from pathlib import Path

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
