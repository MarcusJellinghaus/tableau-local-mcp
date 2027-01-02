"""Aliases, folders and table calculations: bad inputs raise ToolFailure and change nothing."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp import state
from tableau_local_mcp.tools import calc_fields as cf
from tableau_local_mcp.tools import field_organization as fo
from tableau_local_mcp.workbook_io import _check_path, _parse_workbook

_SALES_TWB = """<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource caption='Sales' name='federated.sales'>
      <column caption='Amount' datatype='real' name='[Amount_1]' role='measure' type='quantitative' />
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal'><aliases><alias key='"North"' value='N' /></aliases></column>
      <column caption='Running' datatype='real' name='[Calculation_TC_Running]' role='measure' type='quantitative'><calculation class='tableau' formula='RUNNING_SUM(1)' /></column>
    </datasource>
  </datasources>
  <worksheets />
</workbook>
"""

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


def _snapshot(path: Path) -> bytes:
    return etree.tostring(state.context.workbooks[_check_path(str(path))])


def _alias(**kwargs: Any) -> tuple[Callable[..., Any], type[Any], dict[str, Any]]:
    return (fo.add_alias, fo.AddAliasInput, kwargs)


def _folder(**kwargs: Any) -> tuple[Callable[..., Any], type[Any], dict[str, Any]]:
    return (fo.modify_folder, fo.OrganizeFoldersInput, kwargs)


def _table_calc(**kwargs: Any) -> tuple[Callable[..., Any], type[Any], dict[str, Any]]:
    args = {"field_name": "Moving", "formula": "WINDOW_AVG(SUM([Amount]))", **kwargs}
    return (cf.add_calculated_field, cf.AddCalculatedFieldInput, args)


@pytest.mark.parametrize(
    ("call", "message"),
    [
        pytest.param(
            _alias(field_name="Region", aliases={}),
            "^No aliases given.$",
            id="alias-empty",
        ),
        pytest.param(
            _alias(field_name="Nope", aliases={"a": "b"}),
            "^Field 'Nope' not found in datasource 'Sales'. list_fields shows the names.$",
            id="alias-unknown-field",
        ),
        pytest.param(
            _alias(field_name="Region", aliases={"East": 1, "West": "W"}),
            "^Alias values must be text: East$",
            id="alias-not-text",
        ),
        pytest.param(
            _folder(folder_name="Money", field_names=["Amount", "Nope", "Gone"]),
            "^Field\\(s\\) not found in datasource 'Sales': Nope, Gone\\. "
            "list_fields shows the names\\.$",
            id="folder-unknown-field",
        ),
        pytest.param(
            _table_calc(compute_using=["Region", "Nope"]),
            "^Field\\(s\\) not found in datasource 'Sales': Nope\\. "
            "list_fields shows the names\\.$",
            id="table-calc-unknown-compute-using",
        ),
        pytest.param(
            _table_calc(field_name="Running"),
            "^A field named 'Running' already exists in datasource 'Sales'\\.",
            id="table-calc-used-name",
        ),
        pytest.param(
            _table_calc(formula="REGEXP_MATCH([Region], '\b')"),
            r"\\u0008 at position 25",
            id="table-calc-control-char",
        ),
    ],
)
def test_failure_raises_and_changes_nothing(
    write_twb: Callable[[str], Path],
    run_tool: Callable[..., str],
    call: tuple[Callable[..., Any], type[Any], dict[str, Any]],
    message: str,
) -> None:
    path = write_twb(_SALES_TWB)
    _parse_workbook(str(path))
    before = _snapshot(path)
    tool, model, args = call

    with pytest.raises(ToolFailure, match=message):
        run_tool(tool, model, file_path=str(path), **args)

    assert _snapshot(path) == before


def test_table_calc_several_datasources_without_name_is_an_error(
    write_twb: Callable[[str], Path], run_tool: Callable[..., str]
) -> None:
    path = write_twb(_TWO_DS_TWB)
    tool, model, args = _table_calc()

    with pytest.raises(ToolFailure) as caught:
        run_tool(tool, model, file_path=str(path), **args)

    assert "First" in str(caught.value)
    assert "Second" in str(caught.value)
