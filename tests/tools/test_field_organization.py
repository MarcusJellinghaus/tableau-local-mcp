"""Tests for the tools that add aliases, folders and table calculations."""

from collections.abc import Callable
from pathlib import Path

from lxml import etree

from tableau_local_mcp import state
from tableau_local_mcp.tools import field_organization as fo
from tableau_local_mcp.workbook_io import _check_path

_SALES_TWB = """<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource caption='Sales' name='federated.sales'>
{body}
    </datasource>
  </datasources>
  <worksheets />
</workbook>
"""

_COLUMNS = """\
      <column caption='Amount' datatype='real' name='[Amount_1]' role='measure' type='quantitative' />
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />"""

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

_WITH_SHEET_TWB = """<?xml version='1.0' encoding='utf-8'?>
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
        </view>
      </table>
    </worksheet>
  </worksheets>
</workbook>
"""


def _sales(body: str = _COLUMNS) -> str:
    return _SALES_TWB.format(body=body)


def _ds(path: Path) -> etree._Element:
    ds = (
        state.context.workbooks[_check_path(str(path))]
        .getroot()
        .find("./datasources/datasource")
    )
    assert ds is not None
    return ds


def test_alias_unknown_field_is_an_error(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_sales())
    reply = run_tool(
        fo.tableau_add_alias,
        fo.AddAliasInput,
        filepath=str(path),
        field_name="Nope",
        aliases={"a": "b"},
    )

    assert reply.startswith("Error: Field 'Nope' not found"), reply
    cached = state.context.workbooks.get(_check_path(str(path)))
    if cached is not None:
        assert len(_ds(path).findall("column")) == 2


def test_alias_lands_on_top_level_column_not_raw_connection_column(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    body = (
        "      <connection class='federated'>\n"
        "        <column name='Region' />\n"
        "      </connection>\n" + _COLUMNS
    )
    path = write_twb(_sales(body))
    reply = run_tool(
        fo.tableau_add_alias,
        fo.AddAliasInput,
        filepath=str(path),
        field_name="Region",
        aliases={"East": "E"},
    )

    assert not reply.startswith("Error"), reply
    ds = _ds(path)
    raw = ds.find("connection/column")
    assert raw is not None
    assert raw.find("aliases") is None
    top = ds.find("column[@name='[Region]']")
    assert top is not None
    alias = top.find("aliases/alias")
    assert alias is not None
    assert alias.get("key") == '"East"'
    assert alias.get("value") == "E"


def test_alias_goes_before_desc_without_enabled(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    body = (
        "      <column caption='Region' datatype='string' name='[Region]' "
        "role='dimension' type='nominal'>\n"
        "        <desc><formatted-text><run>Sales region</run></formatted-text></desc>\n"
        "      </column>"
    )
    path = write_twb(_sales(body))
    reply = run_tool(
        fo.tableau_add_alias,
        fo.AddAliasInput,
        filepath=str(path),
        field_name="region",
        aliases={"East": "E"},
    )

    assert not reply.startswith("Error"), reply
    col = _ds(path).find("column")
    assert col is not None
    assert [child.tag for child in col] == ["aliases", "desc"]
    aliases = col.find("aliases")
    assert aliases is not None
    assert aliases.get("enabled") is None


def test_folder_item_uses_column_name_for_caption(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_sales())
    reply = run_tool(
        fo.tableau_organize_folders,
        fo.OrganizeFoldersInput,
        filepath=str(path),
        folder_name="Money",
        field_names=["Amount"],
    )

    assert not reply.startswith("Error"), reply
    assert "Role" not in reply
    items = _ds(path).findall("folders-common/folder/folder-item")
    assert [item.get("name") for item in items] == ["[Amount_1]"]


def test_folder_unknown_field_is_an_error_and_creates_nothing(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_sales())
    reply = run_tool(
        fo.tableau_organize_folders,
        fo.OrganizeFoldersInput,
        filepath=str(path),
        folder_name="Money",
        field_names=["Amount", "Nope", "Gone"],
    )

    assert reply.startswith("Error: Field(s) not found"), reply
    assert "Nope, Gone" in reply
    cached = state.context.workbooks.get(_check_path(str(path)))
    if cached is not None:
        assert _ds(path).find("folders-common") is None


def test_table_calc_several_datasources_without_name_is_an_error(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_TWO_DS_TWB)
    reply = run_tool(
        fo.tableau_add_table_calculation,
        fo.AddTableCalculationInput,
        filepath=str(path),
        field_name="Running",
        formula="RUNNING_SUM(1)",
    )

    assert reply.startswith("Error"), reply
    assert "First" in reply
    assert "Second" in reply


def test_table_calc_lands_in_top_level_datasource(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_WITH_SHEET_TWB)
    reply = run_tool(
        fo.tableau_add_table_calculation,
        fo.AddTableCalculationInput,
        filepath=str(path),
        field_name="Running",
        formula="RUNNING_SUM(1)",
        datasource_name="Sales",
    )

    assert not reply.startswith("Error"), reply
    root = state.context.workbooks[_check_path(str(path))].getroot()
    assert root.findall("./datasources/datasource/column[@caption='Running']")
    assert root.findall(".//worksheet//column") == []


def test_table_calc_column_goes_before_layout(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_sales(_COLUMNS + "\n      <layout dim-ordering='alphabetic' />"))
    reply = run_tool(
        fo.tableau_add_table_calculation,
        fo.AddTableCalculationInput,
        filepath=str(path),
        field_name="Running",
        formula="RUNNING_SUM(1)",
    )

    assert not reply.startswith("Error"), reply
    tags = [child.tag for child in _ds(path)]
    assert tags == ["column", "column", "column", "layout"]


def test_table_calc_single_addressing_field(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_sales())
    reply = run_tool(
        fo.tableau_add_table_calculation,
        fo.AddTableCalculationInput,
        filepath=str(path),
        field_name="Running",
        formula="RUNNING_SUM(1)",
        addressing="Region",
    )

    assert not reply.startswith("Error"), reply
    calc = _ds(path).find("column[@caption='Running']/calculation")
    assert calc is not None
    tcs = calc.findall("table-calc")
    assert len(tcs) == 1
    assert tcs[0].get("ordering-type") == "Field"
    assert tcs[0].get("ordering-field") == "[federated.sales].[Region]"
    assert calc.find(".//table-calc-field") is None


def test_table_calc_several_addressing_fields(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_sales())
    reply = run_tool(
        fo.tableau_add_table_calculation,
        fo.AddTableCalculationInput,
        filepath=str(path),
        field_name="Running",
        formula="RUNNING_SUM(1)",
        addressing="Region, Amount",
    )

    assert not reply.startswith("Error"), reply
    calc = _ds(path).find("column[@caption='Running']/calculation")
    assert calc is not None
    tc = calc.find("table-calc")
    assert tc is not None
    assert tc.get("ordering-type") == "Field"
    assert tc.get("ordering-field") is None
    assert [o.get("field") for o in tc.findall("order")] == [
        "[federated.sales].[Region]",
        "[federated.sales].[Amount_1]",
    ]
    assert calc.find(".//table-calc-field") is None


def test_table_calc_unknown_addressing_field_is_an_error(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_sales())
    reply = run_tool(
        fo.tableau_add_table_calculation,
        fo.AddTableCalculationInput,
        filepath=str(path),
        field_name="Running",
        formula="RUNNING_SUM(1)",
        addressing="Region,Nope",
    )

    assert reply.startswith("Error: Field(s) not found"), reply
    assert "Nope" in reply
    cached = state.context.workbooks.get(_check_path(str(path)))
    if cached is not None:
        assert _ds(path).find("column[@caption='Running']") is None
