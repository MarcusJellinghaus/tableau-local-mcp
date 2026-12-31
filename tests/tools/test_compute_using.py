"""compute_using of tableau_add_calculated_field: what a table calculation computes along."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import ValidationError

from tableau_local_mcp.tools import calc_fields as cf
from tableau_local_mcp.workbook_io import _parse_workbook

_TWB = """<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource caption='Sales' name='federated.sales'>
      <column caption='Amount' datatype='real' name='[Amount_1]' role='measure' type='quantitative' />
      <column caption='Region' datatype='string' name='[Region]' role='dimension' type='nominal' />
      <column caption='City, State' datatype='string' name='[City]' role='dimension' type='nominal' />
    </datasource>
  </datasources>
  <worksheets />
</workbook>
"""
_RUNNING = "RUNNING_SUM(SUM([Amount]))"
_WARNING = (
    "Warning: compute_using has no effect unless the formula, or a field it uses, "
    "is a table calculation."
)

Run = Callable[..., str]
Write = Callable[[str], Path]


def _add(run_tool: Run, path: Path, formula: str = _RUNNING, **more: Any) -> str:
    args = {"field_name": "Running", **more}
    return run_tool(
        cf.tableau_add_calculated_field,
        cf.AddCalculatedFieldInput,
        filepath=str(path),
        formula=formula,
        **args,
    )


def _column(path: Path) -> etree._Element:
    root = _parse_workbook(str(path)).getroot()
    [column] = root.findall("datasources/datasource/column[@caption='Running']")
    return column


def _table_calc(path: Path) -> etree._Element:
    [table_calc] = _column(path).findall("calculation/table-calc")
    assert table_calc.get("ordering-type") == "Field"
    return table_calc


def test_one_field_is_the_ordering_field(write_twb: Write, run_tool: Run) -> None:
    path = write_twb(_TWB)

    reply = _add(run_tool, path, compute_using=["region"])

    assert reply == "Added calculated field 'Running' ([Calculation_Running])."
    table_calc = _table_calc(path)
    assert table_calc.get("ordering-field") == "[federated.sales].[Region]"
    assert len(table_calc) == 0


def test_two_fields_are_orders(write_twb: Write, run_tool: Run) -> None:
    path = write_twb(_TWB)

    _add(run_tool, path, compute_using=["Region", "Amount"])

    table_calc = _table_calc(path)
    assert table_calc.get("ordering-field") is None
    assert [order.get("field") for order in table_calc.findall("order")] == [
        "[federated.sales].[Region]",
        "[federated.sales].[Amount_1]",
    ]


def test_a_field_name_with_a_comma(write_twb: Write, run_tool: Run) -> None:
    path = write_twb(_TWB)

    _add(run_tool, path, compute_using=["City, State"])

    assert _table_calc(path).get("ordering-field") == "[federated.sales].[City]"


@pytest.mark.parametrize("compute_using", [None, []])
def test_without_fields_no_table_calc_is_written(
    write_twb: Write, run_tool: Run, compute_using: list[str] | None
) -> None:
    path = write_twb(_TWB)

    reply = _add(run_tool, path, compute_using=compute_using)

    assert "Warning" not in reply, reply
    assert _column(path).findall("calculation/table-calc") == []


@pytest.mark.parametrize(
    ("fields", "named"),
    [(["Region", "Nope", "Gone"], "Nope, Gone"), ([" "], "''")],
)
def test_unknown_fields_are_refused_and_nothing_is_inserted(
    write_twb: Write, run_tool: Run, fields: list[str], named: str
) -> None:
    path = write_twb(_TWB)
    before = etree.tostring(_parse_workbook(str(path)))

    with pytest.raises(ToolFailure) as exc:
        _add(run_tool, path, compute_using=fields)

    assert str(exc.value) == f"Field(s) not found in datasource 'Sales': {named}"
    assert etree.tostring(_parse_workbook(str(path))) == before


@pytest.mark.parametrize("formula", ["[Amount] * 2", "SUM([Amount])"])
def test_a_formula_without_a_table_calc_warns(
    write_twb: Write, run_tool: Run, formula: str
) -> None:
    path = write_twb(_TWB)

    reply = _add(run_tool, path, formula, compute_using=["Region"])

    assert reply.endswith(_WARNING), reply
    assert _table_calc(path).get("ordering-field") == "[federated.sales].[Region]"


def test_a_text_table_calculation_is_a_dimension(
    write_twb: Write, run_tool: Run
) -> None:
    path = write_twb(_TWB)

    _add(run_tool, path, "STR(INDEX())", data_type="string", compute_using=["Region"])

    column = _column(path)
    assert column.get("datatype") == "string"
    assert column.get("role") == "dimension"
    assert column.get("type") == "nominal"


@pytest.mark.parametrize(
    "bad",
    [{"field_name": "x" * 201}, {"datatype": "real"}, {"data_type": "float"}],
    ids=["long-name", "old-input", "unknown-type"],
)
def test_the_input_is_refused(bad: dict[str, str]) -> None:
    args = {"filepath": "a.twb", "field_name": "Running", "formula": _RUNNING}

    with pytest.raises(ValidationError):
        cf.AddCalculatedFieldInput.model_validate({**args, **bad})
