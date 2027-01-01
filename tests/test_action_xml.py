"""Tests for reading what workbook actions and dashboards refer to."""

import pytest
from lxml import etree

from tableau_local_mcp.action_xml import (
    _add_params,
    _dashboard_sheets,
    _new_action,
    _target_params,
)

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


@pytest.mark.parametrize(
    ("tag", "activation", "expected"),
    [
        ("action", "select", {"auto-clear": "true", "type": "on-select"}),
        ("action", "menu", {"auto-clear": "true", "type": "explicit"}),
        ("nav-action", "select", {"type": "on-select"}),
        ("nav-action", "hover", {"type": "on-hover"}),
        ("nav-action", "menu", None),
        ("edit-parameter-action", "menu", None),
    ],
)
def test_new_action_writes_the_activation_of_its_tag(
    tag: str, activation: str, expected: dict[str, str] | None
) -> None:
    root = etree.fromstring(
        "<workbook><actions><nav-action name='[Action7_X]' /></actions></workbook>"
    )
    action = _new_action(root, "A", activation, tag=tag)
    assert action.tag == tag
    assert action.get("name", "").startswith("[Action8_")
    found = action.find("activation")
    assert (None if found is None else dict(found.items())) == expected


@pytest.mark.parametrize(
    ("tag", "names"),
    [("nav-action", ["target", "sheet"]), ("edit-parameter-action", ["target"])],
)
def test_target_params_reads_sheet_of_a_nav_action(tag: str, names: list[str]) -> None:
    action = etree.Element(tag)
    _add_params(action, [("target", "a"), ("sheet", "b"), ("other", "c")])
    assert [p.get("name") for p in _target_params(action)] == names
