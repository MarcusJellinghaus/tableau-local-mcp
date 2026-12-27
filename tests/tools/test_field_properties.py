"""Tests for the tools that hide fields and set their description, aggregation and roles."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import ValidationError

from tableau_local_mcp import state
from tableau_local_mcp.tools import field_properties as fp
from tableau_local_mcp.workbook_io import _check_path, _parse_workbook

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
    pytest.param(
        fp.tableau_set_field_properties,
        fp.SetFieldPropertiesInput,
        {"hidden": True},
        id="set_field_properties",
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

    with pytest.raises(ToolFailure) as caught:
        run_tool(tool, model, filepath=str(path), field_name="Region", **args)

    assert "First" in str(caught.value)
    assert "Second" in str(caught.value)
    cached = state.context.workbooks.get(_check_path(str(path)))
    if cached is not None:
        assert etree.tostring(cached) == etree.tostring(etree.parse(str(path)))


@pytest.mark.parametrize(("tool", "model", "args"), _TOOLS)
def test_unknown_field_is_an_error(
    write_twb: Callable[[str], Path],
    run_tool: Callable[..., str],
    tool: Any,
    model: Any,
    args: dict[str, Any],
) -> None:
    path = write_twb(_ONE_DS_WITH_SHEET_TWB)

    with pytest.raises(ToolFailure, match="^Field 'Nope' not found.$"):
        run_tool(tool, model, filepath=str(path), field_name="Nope", **args)


@pytest.mark.parametrize(
    ("tool", "model", "args", "message"),
    [
        pytest.param(
            fp.tableau_set_default_aggregation,
            fp.SetDefaultAggregationInput,
            {"aggregation": "mode"},
            "^Invalid aggregation. Use: sum, avg, ",
            id="aggregation",
        ),
        pytest.param(
            fp.tableau_convert_field_role,
            fp.ConvertFieldRoleInput,
            {"new_role": "attribute"},
            "^new_role must be 'dimension' or 'measure'.$",
            id="role",
        ),
        pytest.param(
            fp.tableau_set_geo_role,
            fp.SetGeoRoleInput,
            {"geo_role": "Planet"},
            "^Unknown geo role 'Planet'. Use: country, ",
            id="geo_role",
        ),
    ],
)
def test_unknown_setting_is_an_error_and_changes_nothing(
    write_twb: Callable[[str], Path],
    run_tool: Callable[..., str],
    tool: Any,
    model: Any,
    args: dict[str, Any],
    message: str,
) -> None:
    path = write_twb(_ONE_DS_WITH_SHEET_TWB)
    before = etree.tostring(_parse_workbook(str(path)))

    with pytest.raises(ToolFailure, match=message):
        run_tool(tool, model, filepath=str(path), field_name="Region", **args)

    assert etree.tostring(state.context.workbooks[_check_path(str(path))]) == before


def test_hide_field_sets_hidden_on_top_level_column(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_ONE_DS_WITH_SHEET_TWB)
    run_tool(
        fp.tableau_hide_field,
        fp.HideFieldInput,
        filepath=str(path),
        field_name="Region",
    )

    root = state.context.workbooks[_check_path(str(path))].getroot()
    top = root.find("./datasources/datasource/column")
    assert top is not None
    assert top.get("hidden") == "true"
    assert root.findall(".//worksheet//*[@hidden]") == []


_OTHER_DS = """    <datasource caption='Other' name='federated.other'>
      <column caption='Region' datatype='string' name='[o]' role='dimension' type='nominal' />
    </datasource>
"""

_OTHER_ON_SHEET = "<datasource caption='Other' name='federated.other' />"


def _props_twb(other: str = "", actions: str = "", dashboards: str = "") -> str:
    """A workbook whose Sales datasource has a field of each kind; Sheet 1 uses Region."""
    sources = "<datasource caption='Sales' name='federated.sales' />"
    if other:
        sources += _OTHER_ON_SHEET
    return f"""<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1' xmlns:user='http://www.tableausoftware.com/xml/user'>
  <datasources>
    <datasource hasconnection='false' inline='true' name='Parameters'>
      <column caption='Threshold' datatype='integer' name='[Parameter 1]' param-domain-type='any' role='measure' type='quantitative' value='10'>
        <calculation class='tableau' formula='10' />
      </column>
    </datasource>
    <datasource caption='Sales' name='federated.sales'>
      <connection class='hyper'>
        <relation name='t' table='[t]' type='table'>
          <columns><column datatype='string' name='cust_rgn_cd' /></columns>
        </relation>
      </connection>
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
      <column aggregation='Sum' caption='Amount' datatype='real' name='[Amount]' role='measure' type='quantitative' />
      <column caption='Region (group)' datatype='string' name='[Region (group)]' role='dimension' type='nominal'>
        <calculation class='categorical-bin' column='[Region]' new-bin='true'>
          <bin value='&quot;A&quot;'><value>&quot;East&quot;</value></bin>
        </calculation>
      </column>
      <column caption='Amount (bin)' datatype='integer' name='[Amount (bin)]' role='dimension' type='ordinal'>
        <calculation class='bin' decimals='0' formula='[Amount]' peg='0' size='10' />
      </column>
      <group caption='Top Regions' name='[Top Regions]' name-style='unqualified' user:ui-builder='filter-group'>
        <groupfilter function='member' level='[Region]' member='&quot;East&quot;' />
      </group>
    </datasource>
{other}  </datasources>
  <worksheets>
    <worksheet name='Sheet 1'>
      <table>
        <view>
          <datasources>{sources}</datasources>
          <datasource-dependencies datasource='federated.sales'>
            <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
            <column-instance column='[Region]' derivation='None' name='[none:Region:nk]' pivot='key' type='nominal' />
          </datasource-dependencies>
        </view>
        <rows>[federated.sales].[none:Region:nk]</rows>
        <cols />
      </table>
    </worksheet>
  </worksheets>
  {dashboards}
  <actions>{actions}</actions>
</workbook>
"""


_MARK = (
    "<action caption='Mark' name='[Action1]'><activation type='on-select' />"
    "<source type='sheet' worksheet='Sheet 1' /><command command='tsc:brush'>"
    "<param name='field-captions' value='Region' /></command></action>"
)

_OPEN = (
    "<action caption='Open' name='[Action2]'><activation type='on-select' />"
    "<source type='sheet' worksheet='Sheet 1' />"
    "<link caption='x' expression='https://x/?r=&lt;Region&gt;' /></action>"
)

_WEB_DASH = (
    "<dashboards><dashboard name='Dash'><zones>"
    "<zone id='2' type-v2='web' url='https://x/?r=&lt;Region&gt;' />"
    "</zones></dashboard></dashboards>"
)


def _set(run_tool: Callable[..., str], path: Path, field: str, **args: Any) -> str:
    return run_tool(
        fp.tableau_set_field_properties,
        fp.SetFieldPropertiesInput,
        filepath=str(path),
        field_name=field,
        **args,
    )


def _root(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


def _sales_column(path: Path, name: str) -> etree._Element:
    col = _root(path).find(
        f"./datasources/datasource[@name='federated.sales']/column[@name='{name}']"
    )
    assert col is not None
    return col


@pytest.mark.parametrize(
    ("field", "args", "xpath", "reply"),
    [
        pytest.param(
            "Region",
            {"description": "Sales region"},
            "column[@name='[Region]']/desc/formatted-text/run[.='Sales region']",
            "Changed field 'Region': description added.",
            id="description",
        ),
        pytest.param(
            "Amount",
            {"hidden": True},
            "column[@name='[Amount]'][@hidden='true']",
            "Changed field 'Amount': hidden no → yes.",
            id="hidden",
        ),
        pytest.param(
            "Amount",
            {"aggregation": "avg"},
            "column[@name='[Amount]'][@aggregation='Avg']",
            "Changed field 'Amount': aggregation sum → avg.",
            id="aggregation",
        ),
        pytest.param(
            "Amount",
            {"role": "dimension"},
            "column[@name='[Amount]'][@role='dimension'][@type='ordinal']",
            "Changed field 'Amount': role measure → dimension.",
            id="role",
        ),
        pytest.param(
            "Region",
            {"geo_role": "state"},
            "column[@name='[Region]'][@semantic-role='[State].[Name]']",
            "Changed field 'Region': geographic role (not set) → state.",
            id="geo_role",
        ),
        pytest.param(
            "Region",
            {"new_name": "Area"},
            "column[@name='[Region]'][@caption='Area']",
            "Changed field 'Region': name 'Region' → 'Area'. Also updated: 1 sheet copy.",
            id="new_name",
        ),
    ],
)
def test_set_field_properties_one_property(
    write_twb: Callable[[str], Path],
    run_tool: Callable[..., str],
    field: str,
    args: dict[str, Any],
    xpath: str,
    reply: str,
) -> None:
    path = write_twb(_props_twb())

    assert _set(run_tool, path, field, **args) == reply

    sales = _root(path).find("./datasources/datasource[@name='federated.sales']")
    assert sales is not None
    assert sales.xpath(xpath)


def test_set_field_properties_several_at_once(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_props_twb())

    reply = _set(
        run_tool,
        path,
        "Amount",
        new_name="Revenue",
        hidden=True,
        aggregation="Sum",
        role="measure",
    )

    assert reply == (
        "Changed field 'Amount': name 'Amount' → 'Revenue', hidden no → yes,"
        " aggregation sum (unchanged), role measure (unchanged)."
    )
    col = _sales_column(path, "[Amount]")
    assert col.get("caption") == "Revenue"
    assert col.get("hidden") == "true"
    assert col.get("aggregation") == "Sum"


def test_set_field_properties_refusal_changes_nothing(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_props_twb())
    before = etree.tostring(_parse_workbook(str(path)))

    with pytest.raises(ToolFailure, match="^'Region' stays visible: 'Sheet 1' use"):
        _set(run_tool, path, "Region", new_name="Area", hidden=True)

    assert etree.tostring(state.context.workbooks[_check_path(str(path))]) == before


def test_set_field_properties_needs_a_property(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_props_twb())

    with pytest.raises(
        ToolFailure,
        match=(
            "^Give at least one property to change: new_name, description, hidden,"
            " aggregation, role, geo_role.$"
        ),
    ):
        _set(run_tool, path, "Region")


@pytest.mark.parametrize(
    "args", [{"hiden": True}, {"aggregation": "mode"}, {"role": "attribute"}]
)
def test_set_field_properties_refuses_unknown_input_and_value(
    args: dict[str, Any],
) -> None:
    with pytest.raises(ValidationError):
        fp.SetFieldPropertiesInput.model_validate(
            {"filepath": "wb.twb", "field_name": "Region", **args}
        )


def test_set_field_properties_values_in_other_case(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_props_twb())

    reply = _set(run_tool, path, "region", geo_role="State", role="Dimension")

    assert reply == (
        "Changed field 'Region': role dimension (unchanged),"
        " geographic role (not set) → state."
    )
    assert _sales_column(path, "[Region]").get("semantic-role") == "[State].[Name]"


def test_set_field_properties_aggregation_sum_accepted(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_props_twb())

    reply = _set(run_tool, path, "AMOUNT", aggregation="Sum")

    assert reply == "Changed field 'Amount': aggregation sum (unchanged)."


def test_set_field_properties_description_steps(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_props_twb())
    replies = [
        _set(run_tool, path, "Region", description=text)
        for text in ("First", "Second", "Second", "")
    ]

    assert replies == [
        "Changed field 'Region': description added.",
        "Changed field 'Region': description changed.",
        "Changed field 'Region': description unchanged.",
        "Changed field 'Region': description removed.",
    ]
    assert _sales_column(path, "[Region]").find("desc") is None


def test_set_field_properties_geo_role_none(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_props_twb())
    _set(run_tool, path, "Region", geo_role="city")

    reply = _set(run_tool, path, "Region", geo_role="none")

    assert reply == "Changed field 'Region': geographic role city → (not set)."
    assert _sales_column(path, "[Region]").get("semantic-role") is None


def test_set_field_properties_rename_updates_actions(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_props_twb(actions=_MARK + _OPEN))

    reply = _set(run_tool, path, "Region", new_name="Area")

    assert reply == (
        "Changed field 'Region': name 'Region' → 'Area'."
        " Also updated: 1 sheet copy, actions 'Mark', 'Open'."
    )
    root = _root(path)
    param = root.find(".//action[@caption='Mark']/command/param")
    link = root.find(".//action[@caption='Open']/link")
    assert param is not None and link is not None
    assert param.get("value") == "Area"
    assert link.get("expression") == "https://x/?r=<Area>"


def test_set_field_properties_rename_names_kept_and_untouched(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_props_twb(other=_OTHER_DS, actions=_OPEN, dashboards=_WEB_DASH))

    reply = _set(run_tool, path, "Region", datasource_name="Sales", new_name="Area")

    assert reply == (
        "Changed field 'Region': name 'Region' → 'Area'. Also updated: 1 sheet copy."
        " Kept 'Region' in the link of action 'Open': another datasource on its"
        " sheets has a field of that name. Not changed: 'Region' in dashboard 'Dash'."
    )


def test_set_field_properties_rename_raw_connection_column(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_props_twb())

    _set(run_tool, path, "cust_rgn_cd", new_name="Customer region")
    reply = _set(run_tool, path, "customer region", new_name="Customer area")

    assert (
        reply
        == "Changed field 'Customer region': name 'Customer region' → 'Customer area'."
    )
    sales = _root(path).find("./datasources/datasource[@name='federated.sales']")
    assert sales is not None
    direct = sales.findall("column[@name='[cust_rgn_cd]']")
    assert [c.get("caption") for c in direct] == ["Customer area"]
    raw = sales.find("connection//column[@name='cust_rgn_cd']")
    assert raw is not None
    assert sorted(raw.attrib.items()) == [
        ("datatype", "string"),
        ("name", "cust_rgn_cd"),
    ]


@pytest.mark.parametrize(
    ("field", "name"),
    [("Region (group)", "[Region (group)]"), ("Amount (bin)", "[Amount (bin)]")],
)
def test_set_field_properties_rename_group_and_bin(
    write_twb: Callable[[str], Path],
    run_tool: Callable[..., str],
    field: str,
    name: str,
) -> None:
    path = write_twb(_props_twb())

    reply = _set(run_tool, path, field, new_name="Buckets")

    assert reply == f"Changed field '{field}': name '{field}' → 'Buckets'."
    assert _sales_column(path, name).get("caption") == "Buckets"


@pytest.mark.parametrize(
    ("field", "message"),
    [
        (
            "Top Regions",
            "'Top Regions' is a set. This tool changes fields, calculated fields,"
            " groups and bins; change a set with tableau_modify_set.",
        ),
        (
            "threshold",
            "'threshold' is a parameter. This tool changes fields, calculated fields,"
            " groups and bins; change a parameter with tableau_modify_parameter.",
        ),
    ],
)
def test_set_field_properties_refuses_set_and_parameter(
    write_twb: Callable[[str], Path],
    run_tool: Callable[..., str],
    field: str,
    message: str,
) -> None:
    path = write_twb(_props_twb())
    before = etree.tostring(_parse_workbook(str(path)))

    with pytest.raises(ToolFailure) as caught:
        _set(run_tool, path, field, new_name="X")

    assert str(caught.value) == message
    assert etree.tostring(state.context.workbooks[_check_path(str(path))]) == before
