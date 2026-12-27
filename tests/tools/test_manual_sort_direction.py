"""Tests for the direction ``tableau_add_sort`` stores on a manual order."""

from collections.abc import Callable
from pathlib import Path

from lxml import etree

from tableau_local_mcp import state
from tableau_local_mcp.tools import sorts
from tableau_local_mcp.workbook_io import _check_path
from tableau_local_mcp.xml_order import _SORT_TAGS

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
      </table>
    </worksheet>
  </worksheets>
</workbook>
"""


def _sort_elem(path: Path) -> etree._Element:
    view = (
        state.context.workbooks[_check_path(str(path))]
        .getroot()
        .find(".//worksheet//view")
    )
    assert view is not None
    (elem,) = [child for child in view if child.tag in _SORT_TAGS]
    return elem


def _add(run_tool: Callable[..., str], path: Path, **fields: object) -> None:
    run_tool(
        sorts.tableau_add_sort,
        sorts.AddSortInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        field_name="Region",
        **fields,
    )


def test_manual_sort_without_direction_stores_asc(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_TWB)
    _add(run_tool, path, sort_type="manual", manual_order=["West", "East"])

    elem = _sort_elem(path)
    assert elem.tag == "manual-sort"
    assert elem.get("direction") == "ASC"
    buckets = [b.text for b in elem.findall("dictionary/bucket")]
    assert buckets == ['"West"', '"East"']


def test_manual_sort_with_direction_keeps_it(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_TWB)
    _add(
        run_tool,
        path,
        sort_type="manual",
        manual_order=["West", "East"],
        direction="DESC",
    )

    assert _sort_elem(path).get("direction") == "DESC"


def test_natural_sort_without_direction_stays_desc(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_TWB)
    _add(run_tool, path)

    elem = _sort_elem(path)
    assert elem.tag == "natural-sort"
    assert elem.get("direction") == "DESC"
