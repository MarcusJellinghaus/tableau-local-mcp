"""Tests for the tool that traces where a field is used across a workbook."""

from collections.abc import Callable
from pathlib import Path

import pytest

from tableau_local_mcp.tools import field_dependencies

_DS = "federated.region_data"


def _twb(sort_xml: str) -> str:
    return f"""<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource caption='Orders' name='{_DS}'>
      <column caption='Amount' datatype='real' name='[Amount]' role='measure' type='quantitative' />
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
          {sort_xml}
        </view>
      </table>
    </worksheet>
  </worksheets>
</workbook>
"""


@pytest.mark.parametrize(
    ("sort_xml", "field_name"),
    [
        (
            f"<computed-sort column='[{_DS}].[none:Region:nk]' direction='DESC'"
            f" using='[{_DS}].[sum:Amount:qk]' />",
            "Amount",
        ),
        (
            f"<manual-sort column='[{_DS}].[none:Region:nk]' direction='ASC'>"
            "<dictionary><bucket>&quot;East&quot;</bucket></dictionary>"
            "</manual-sort>",
            "Region",
        ),
    ],
    ids=["computed-sort-using", "manual-sort-column"],
)
def test_lists_sort_usage_for_schema_sort_forms(
    write_twb: Callable[[str], Path],
    run_tool: Callable[..., str],
    sort_xml: str,
    field_name: str,
) -> None:
    path = write_twb(_twb(sort_xml))
    reply = run_tool(
        field_dependencies.tableau_get_field_dependencies,
        field_dependencies.FieldDependenciesInput,
        filepath=str(path),
        field_name=field_name,
    )

    assert "- **Sheet 1:** Sort" in reply, reply
