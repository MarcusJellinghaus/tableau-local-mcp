"""Tests for reading what workbook actions and dashboards refer to."""

from lxml import etree

from tableau_local_mcp.action_xml import _dashboard_sheets

_WB = """
<workbook>
  <worksheets>
    <worksheet name='Sheet 1' />
    <worksheet name='Sheet 2' />
  </worksheets>
  <dashboards>
    <dashboard name='D'>
      <zones>
        <zone id='2' type-v2='layout-basic'>
          <zone id='3' name='Sheet 1' type-v2='visual' />
          <zone id='4' name='Sheet 2' param='[ds].[none:Region:nk]' type='filter' />
        </zone>
      </zones>
    </dashboard>
  </dashboards>
</workbook>
"""


def test_dashboard_sheets_takes_visual_zones_and_skips_old_filter_zones() -> None:
    root = etree.fromstring(_WB)
    db = root.find("./dashboards/dashboard")
    assert db is not None
    assert _dashboard_sheets(root, db) == ["Sheet 1"]
