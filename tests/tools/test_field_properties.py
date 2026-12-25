"""Tests for the tools that hide fields and set their description, aggregation and roles."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree

from tableau_local_mcp import state
from tableau_local_mcp.tools import field_properties as fp
from tableau_local_mcp.workbook_io import _check_path

_TWO_DS_TWB = """<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource caption='First' name='federated.first'>
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
    </datasource>
    <datasource caption='Second' name='federated.second'>
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
    </datasource>
  </datasources>
  <worksheets />
</workbook>
"""

_ONE_DS_WITH_SHEET_TWB = """<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource caption='Sales' name='federated.sales'>
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
    </datasource>
  </datasources>
  <worksheets>
    <worksheet name='Sheet 1'>
      <table>
        <view>
          <datasources>
            <datasource caption='Sales' name='federated.sales' />
          </datasources>
          <datasource-dependencies datasource='federated.sales'>
            <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
          </datasource-dependencies>
        </view>
      </table>
    </worksheet>
  </worksheets>
</workbook>
"""

_TOOLS = [
    pytest.param(fp.tableau_hide_field, fp.HideFieldInput, {"hidden": True}, id="hide"),
    pytest.param(
        fp.tableau_set_field_description,
        fp.SetFieldDescriptionInput,
        {"description": "d"},
        id="description",
    ),
    pytest.param(
        fp.tableau_set_default_aggregation,
        fp.SetDefaultAggregationInput,
        {"aggregation": "avg"},
        id="aggregation",
    ),
    pytest.param(
        fp.tableau_convert_field_role,
        fp.ConvertFieldRoleInput,
        {"new_role": "dimension"},
        id="role",
    ),
    pytest.param(
        fp.tableau_set_geo_role,
        fp.SetGeoRoleInput,
        {"geo_role": "country"},
        id="geo_role",
    ),
]


@pytest.mark.parametrize(("tool", "model", "args"), _TOOLS)
def test_several_datasources_without_name_is_an_error(
    write_twb: Callable[[str], Path],
    run_tool: Callable[..., str],
    tool: Any,
    model: Any,
    args: dict[str, Any],
) -> None:
    path = write_twb(_TWO_DS_TWB)
    reply = run_tool(tool, model, filepath=str(path), field_name="Region", **args)

    assert reply.startswith("Error")
    assert "First" in reply
    assert "Second" in reply
    cached = state.context.workbooks.get(_check_path(str(path)))
    if cached is not None:
        assert etree.tostring(cached) == etree.tostring(etree.parse(str(path)))


def test_hide_field_sets_hidden_on_top_level_column(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_ONE_DS_WITH_SHEET_TWB)
    reply = run_tool(
        fp.tableau_hide_field,
        fp.HideFieldInput,
        filepath=str(path),
        field_name="Region",
    )

    assert not reply.startswith("Error"), reply
    root = state.context.workbooks[_check_path(str(path))].getroot()
    top = root.find("./datasources/datasource/column")
    assert top is not None
    assert top.get("hidden") == "true"
    assert root.findall(".//worksheet//*[@hidden]") == []
