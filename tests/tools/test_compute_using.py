"""compute_using of the calculated field tools: what a table calculation computes along."""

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
        cf.add_calculated_field,
        cf.AddCalculatedFieldInput,
        file_path=str(path),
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

    assert str(exc.value) == (
        f"Field(s) not found in datasource 'Sales': {named}. list_fields shows the names."
    )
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


_REF = "[federated.sales].[{}]"
_OWN_SETTING = (
    "<column-instance column='[Calculation_1]' derivation='User' "
    "name='[usr:Calculation_1:qk]' pivot='key' type='quantitative'>"
    "<table-calc ordering-type='Rows' /></column-instance>"
)


def _existing(*ordering: str) -> str:
    """A workbook with a table calculation and a sheet's copy of it.

    The sheet has its own setting on a column instance.
    """
    table_calc = "".join(
        f"<table-calc ordering-field='{_REF.format(name)}' ordering-type='Field' />"
        for name in ordering
    )
    column = (
        "<column caption='Running' datatype='real' name='[Calculation_1]' "
        "role='measure' type='quantitative'><calculation class='tableau' "
        f"formula='RUNNING_SUM(SUM([Amount_1]))'>{table_calc}</calculation></column>"
    )
    sheet = (
        "<worksheets><worksheet name='Sheet 1'><table><view>"
        "<datasource-dependencies datasource='federated.sales'>"
        f"{column}{_OWN_SETTING}"
        "</datasource-dependencies></view></table></worksheet></worksheets>"
    )
    return _TWB.replace("    </datasource>", f"{column}</datasource>").replace(
        "<worksheets />", sheet
    )


def _modify(run_tool: Run, path: Path, **more: Any) -> str:
    return run_tool(
        cf.modify_calculated_field,
        cf.ModifyCalculatedFieldInput,
        file_path=str(path),
        field_name="Running",
        **more,
    )


def _settings(path: Path) -> list[list[str]]:
    """The fields computed along: of the field, then of its copy in the sheet."""
    root = _parse_workbook(str(path)).getroot()
    columns = root.findall(".//column[@caption='Running']")
    assert len(columns) == 2
    return [
        [
            value
            for elem in column.iter("table-calc", "order")
            if (value := elem.get("ordering-field") or elem.get("field"))
        ]
        for column in columns
    ]


def _own_setting(path: Path) -> bytes:
    root = _parse_workbook(str(path)).getroot()
    [instance] = root.findall(".//column-instance")
    return etree.tostring(instance)


@pytest.mark.parametrize(
    ("before", "given", "after", "said"),
    [
        ([], ["region"], ["Region"], "Compute using set: region."),
        (
            ["Region"],
            ["Amount", "City, State"],
            ["Amount_1", "City"],
            "Compute using set: Amount, City, State.",
        ),
        (["Region"], [], [], "Compute using cleared."),
    ],
    ids=["set", "replace", "clear"],
)
def test_compute_using_alone_changes_the_field_and_its_copies(
    write_twb: Write,
    run_tool: Run,
    before: list[str],
    given: list[str],
    after: list[str],
    said: str,
) -> None:
    path = write_twb(_existing(*before))
    own = _own_setting(path)

    reply = _modify(run_tool, path, compute_using=given)

    assert reply == f"Changed calculated field 'Running'. {said}"
    expected = [_REF.format(name) for name in after]
    assert _settings(path) == [expected, expected]
    assert _own_setting(path) == own


def test_left_out_keeps_the_setting(write_twb: Write, run_tool: Run) -> None:
    path = write_twb(_existing("Region"))

    reply = _modify(run_tool, path, formula="RUNNING_AVG(SUM([Amount]))")

    assert "Compute using" not in reply, reply
    assert _settings(path) == [[_REF.format("Region")]] * 2


@pytest.mark.parametrize(
    ("compute_using", "warns"), [(["Region"], True), ([], False), (None, False)]
)
def test_a_new_formula_without_a_table_calc_warns_only_with_fields(
    write_twb: Write,
    run_tool: Run,
    compute_using: list[str] | None,
    warns: bool,
) -> None:
    path = write_twb(_existing())

    reply = _modify(
        run_tool, path, formula="SUM([Amount])", compute_using=compute_using
    )

    assert reply.endswith(_WARNING) is warns, reply


@pytest.mark.parametrize(
    ("more", "message"),
    [
        ({}, "Nothing to change: give formula, data_type or compute_using."),
        (
            {"formula": "1", "compute_using": ["Nope"]},
            "Field(s) not found in datasource 'Sales': Nope. list_fields shows the names.",
        ),
    ],
    ids=["nothing", "unknown-field"],
)
def test_a_refused_change_leaves_the_workbook(
    write_twb: Write, run_tool: Run, more: dict[str, Any], message: str
) -> None:
    path = write_twb(_existing("Region"))
    before = etree.tostring(_parse_workbook(str(path)))

    with pytest.raises(ToolFailure) as exc:
        _modify(run_tool, path, **more)

    assert str(exc.value) == message
    assert etree.tostring(_parse_workbook(str(path))) == before


@pytest.mark.parametrize(
    "bad",
    [{"field_name": "x" * 201}, {"datatype": "real"}, {"data_type": "float"}],
    ids=["long-name", "old-input", "unknown-type"],
)
def test_the_input_is_refused(bad: dict[str, str]) -> None:
    args = {"file_path": "a.twb", "field_name": "Running", "formula": _RUNNING}

    with pytest.raises(ValidationError):
        cf.AddCalculatedFieldInput.model_validate({**args, **bad})
