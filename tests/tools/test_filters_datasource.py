"""Tests for the tools that add and remove datasource filters."""

from collections.abc import Callable
from pathlib import Path

from lxml import etree

from tableau_local_mcp import state
from tableau_local_mcp.tools import filters_datasource as fd
from tableau_local_mcp.workbook_io import _check_path

_TWB = """<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource caption='Sales' name='federated.sales'>
      <column caption='Amount' datatype='real' name='[Amount_1]' role='measure' type='quantitative' />
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
    </datasource>
  </datasources>
  <worksheets />
</workbook>
"""

_TWO_DS_TWB = """<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource caption='Sales' name='federated.sales'>
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
      <filter class='categorical' column='[Region]' />
    </datasource>
    <datasource caption='Targets' name='federated.targets'>
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
      <filter class='categorical' column='[Region]' />
    </datasource>
  </datasources>
  <worksheets />
</workbook>
"""

_FILTERED_TWB = """<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource caption='Orders' name='federated.orders'>
      <column caption='Sales' datatype='real' name='[Sales]' role='measure' type='quantitative' />
      <column caption='Sales Target' datatype='real' name='[Sales Target]' role='measure' type='quantitative' />
      <column caption='Profit Ratio' datatype='real' name='[Calculation_1]' role='measure' type='quantitative'>
        <calculation class='tableau' formula='SUM([Sales]) / SUM([Sales Target])' />
      </column>
      <filter class='quantitative' column='[Sales]' included-values='in-range'><min>1</min></filter>
      <filter class='quantitative' column='[Sales Target]' included-values='in-range'><min>1</min></filter>
      <filter class='quantitative' column='[Calculation_1]' included-values='in-range'><min>0</min></filter>
    </datasource>
  </datasources>
  <worksheets />
</workbook>
"""


def _ds(path: Path, index: int = 0) -> etree._Element:
    return (
        state.context.workbooks[_check_path(str(path))]
        .getroot()
        .findall("./datasources/datasource")[index]
    )


def test_add_uses_internal_name_of_captioned_field(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_TWB)
    reply = run_tool(
        fd.tableau_add_datasource_filter,
        fd.AddDatasourceFilterInput,
        filepath=str(path),
        field_name="Amount",
        include_values=["1"],
    )

    assert not reply.startswith("Error"), reply
    filters = _ds(path).findall("filter")
    assert [f.get("column") for f in filters] == ["[Amount_1]"]


def test_add_unknown_field_is_an_error_and_adds_no_filter(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_TWB)
    reply = run_tool(
        fd.tableau_add_datasource_filter,
        fd.AddDatasourceFilterInput,
        filepath=str(path),
        field_name="Missing",
        include_values=["x"],
    )

    assert reply.startswith("Error: Field 'Missing' not found in datasource"), reply
    cached = state.context.workbooks.get(_check_path(str(path)))
    if cached is not None:
        assert cached.getroot().findall(".//filter") == []


def test_add_twice_on_same_field_keeps_one_filter(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_TWB)
    for values in (["East"], ["West"]):
        reply = run_tool(
            fd.tableau_add_datasource_filter,
            fd.AddDatasourceFilterInput,
            filepath=str(path),
            field_name="Region",
            include_values=values,
        )
        assert not reply.startswith("Error"), reply

    filters = _ds(path).findall("filter")
    assert len(filters) == 1
    members = [gf.get("member") for gf in filters[0].iter("groupfilter")]
    assert '"West"' in members
    assert '"East"' not in members


def test_add_range_writes_min_and_max_children(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_TWB)
    reply = run_tool(
        fd.tableau_add_datasource_filter,
        fd.AddDatasourceFilterInput,
        filepath=str(path),
        field_name="Amount",
        min_value="1",
        max_value="9",
    )

    assert not reply.startswith("Error"), reply
    (filt,) = _ds(path).findall("filter")
    assert filt.get("min") is None
    assert filt.get("max") is None
    assert [(child.tag, child.text) for child in filt] == [("min", "1"), ("max", "9")]


def test_remove_without_datasource_name_is_ambiguous_and_keeps_filters(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_TWO_DS_TWB)
    reply = run_tool(
        fd.tableau_remove_datasource_filter,
        fd.RemoveDatasourceFilterInput,
        filepath=str(path),
    )

    assert reply.startswith("Error"), reply
    assert "Sales" in reply
    assert "Targets" in reply
    cached = state.context.workbooks.get(_check_path(str(path)))
    if cached is not None:
        assert len(cached.getroot().findall("./datasources/datasource/filter")) == 2


def test_remove_by_field_does_not_touch_similar_names(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_FILTERED_TWB)
    reply = run_tool(
        fd.tableau_remove_datasource_filter,
        fd.RemoveDatasourceFilterInput,
        filepath=str(path),
        field_name="Sales",
    )

    assert not reply.startswith("Error"), reply
    columns = [f.get("column") for f in _ds(path).findall("filter")]
    assert columns == ["[Sales Target]", "[Calculation_1]"]


def test_remove_by_caption_of_calculated_field(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_FILTERED_TWB)
    reply = run_tool(
        fd.tableau_remove_datasource_filter,
        fd.RemoveDatasourceFilterInput,
        filepath=str(path),
        field_name="Profit Ratio",
    )

    assert not reply.startswith("Error"), reply
    columns = [f.get("column") for f in _ds(path).findall("filter")]
    assert columns == ["[Sales]", "[Sales Target]"]
