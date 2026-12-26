"""Tests for the tools that add and remove datasource filters."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp import state
from tableau_local_mcp.tools import filters_datasource as fd
from tableau_local_mcp.workbook_io import _check_path, _parse_workbook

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

    assert reply.startswith("Successfully added datasource filter"), reply
    filters = _ds(path).findall("filter")
    assert [f.get("column") for f in filters] == ["[Amount_1]"]


def test_add_unknown_field_is_an_error_and_adds_no_filter(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_TWB)
    with pytest.raises(ToolFailure, match="^Field 'Missing' not found in datasource"):
        run_tool(
            fd.tableau_add_datasource_filter,
            fd.AddDatasourceFilterInput,
            filepath=str(path),
            field_name="Missing",
            include_values=["x"],
        )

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
        assert reply.startswith("Successfully added datasource filter"), reply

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

    assert reply.startswith("Successfully added datasource filter"), reply
    (filt,) = _ds(path).findall("filter")
    assert filt.get("min") is None
    assert filt.get("max") is None
    assert [(child.tag, child.text) for child in filt] == [("min", "1"), ("max", "9")]


_INCLUDE: dict[str, Any] = {"include_values": ["East"]}
_EXCLUDE: dict[str, Any] = {"exclude_values": ["West"]}
_MIN: dict[str, Any] = {"min_value": "1"}
_MAX: dict[str, Any] = {"max_value": "9"}


@pytest.mark.parametrize(
    ("args", "names"),
    [
        (
            {**_INCLUDE, **_EXCLUDE, **_MIN, **_MAX},
            "include_values, exclude_values, min_value and max_value",
        ),
        ({**_EXCLUDE, **_MIN}, "exclude_values and min_value"),
        ({**_EXCLUDE, **_MAX}, "exclude_values and max_value"),
        ({**_INCLUDE, **_EXCLUDE}, "include_values and exclude_values"),
        ({**_INCLUDE, **_MIN}, "include_values and min_value"),
        ({**_INCLUDE, **_MAX}, "include_values and max_value"),
    ],
    ids=[
        "all",
        "exclude_min",
        "exclude_max",
        "include_exclude",
        "include_min",
        "include_max",
    ],
)
def test_add_criteria_of_different_kinds_is_an_error_and_changes_nothing(
    write_twb: Callable[[str], Path],
    run_tool: Callable[..., str],
    args: dict[str, Any],
    names: str,
) -> None:
    path = write_twb(_TWB)
    before = etree.tostring(_parse_workbook(str(path)))

    with pytest.raises(ToolFailure) as failure:
        run_tool(
            fd.tableau_add_datasource_filter,
            fd.AddDatasourceFilterInput,
            filepath=str(path),
            field_name="Region",
            **args,
        )

    assert str(failure.value) == f"{names} can't be combined; give only one kind."
    assert etree.tostring(state.context.workbooks[_check_path(str(path))]) == before


def test_add_empty_criteria_count_as_not_given(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_TWB)
    reply = run_tool(
        fd.tableau_add_datasource_filter,
        fd.AddDatasourceFilterInput,
        filepath=str(path),
        field_name="Region",
        include_values=["East"],
        exclude_values=[],
        min_value="",
    )

    assert reply.startswith("Successfully added datasource filter"), reply
    (filt,) = _ds(path).findall("filter")
    assert filt.get("class") == "categorical"
    (outer,) = filt.findall("groupfilter")
    enumeration = outer.get("{http://www.tableausoftware.com/xml/user}ui-enumeration")
    assert enumeration == "inclusive"


def test_remove_without_datasource_name_is_ambiguous_and_keeps_filters(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_TWO_DS_TWB)
    with pytest.raises(ToolFailure) as failure:
        run_tool(
            fd.tableau_remove_datasource_filter,
            fd.RemoveDatasourceFilterInput,
            filepath=str(path),
        )

    assert "Sales" in str(failure.value)
    assert "Targets" in str(failure.value)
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

    assert reply.startswith("✅ Removed 1 datasource filter(s)"), reply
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

    assert reply.startswith("✅ Removed 1 datasource filter(s)"), reply
    columns = [f.get("column") for f in _ds(path).findall("filter")]
    assert columns == ["[Sales]", "[Sales Target]"]


def test_remove_without_matching_filter_is_an_error(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_FILTERED_TWB)

    with pytest.raises(ToolFailure, match=r"^No matching datasource filters found\.$"):
        run_tool(
            fd.tableau_remove_datasource_filter,
            fd.RemoveDatasourceFilterInput,
            filepath=str(path),
            field_name="Profit",
        )

    assert len(_parse_workbook(str(path)).getroot().findall(".//filter")) == 3
