"""Tests for the tool that analyses worksheet and dashboard visuals."""

from collections.abc import Callable
from pathlib import Path

from tableau_local_mcp.tools import analysis_visuals

_DS = "federated.region_data"

_TWB = f"""<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource caption='Orders' name='{_DS}'>
      <column caption='Sales' datatype='real' name='[Sales]' role='measure' type='quantitative' />
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
      <column caption='Category' datatype='string' name='[Category]' role='dimension' type='nominal' />
    </datasource>
  </datasources>
  <worksheets>
    <worksheet name='Sheet 1'>
      <table>
        <view>
          <datasources>
            <datasource caption='Orders' name='{_DS}' />
          </datasources>
          <computed-sort column='[{_DS}].[none:Region:nk]' direction='DESC' using='[{_DS}].[sum:Sales:qk]' />
          <natural-sort column='[{_DS}].[none:Category:nk]' direction='ASC' />
        </view>
        <rows>[{_DS}].[none:Region:nk]</rows>
        <cols>[{_DS}].[sum:Sales:qk]</cols>
      </table>
    </worksheet>
  </worksheets>
</workbook>
"""


def test_lists_computed_and_natural_sorts(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_TWB)
    reply = run_tool(
        analysis_visuals.tableau_analyze_visuals,
        analysis_visuals.AnalyzeVisualsInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
    )

    assert "**Sorts:**" in reply, reply
    sorts_block = reply.split("**Sorts:**", 1)[1]
    assert (
        f"- `[{_DS}].[none:Region:nk]` DESC (by: [{_DS}].[sum:Sales:qk])" in sorts_block
    )
    assert f"- `[{_DS}].[none:Category:nk]` ASC" in sorts_block
