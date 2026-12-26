"""tableau_modify_calculated_field refuses a formula that makes the field refer to itself."""

from collections.abc import Callable
from pathlib import Path

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.tools import calc_fields as cf
from tableau_local_mcp.workbook_io import _parse_workbook

Run = Callable[..., str]

_RAW = (
    "<column caption='Amount' datatype='real' name='[Amount]' role='measure' "
    "type='quantitative' />"
    "<column caption='Region' datatype='string' name='[Region]' role='dimension' "
    "type='nominal' />"
)


def _calc(name: str, caption: str, formula: str) -> str:
    return (
        f"<column caption='{caption}' datatype='real' name='{name}' role='measure' "
        f"type='quantitative'><calculation class='tableau' formula='{formula}' />"
        "</column>"
    )


_NET = _calc("[Calculation_1]", "Net Amount", "[Amount] / 1.19")


def _twb(*sales: str, other: str = "") -> str:
    """Sales with Amount, Region, Net Amount and more fields; Other with its own."""
    return (
        "<?xml version='1.0' encoding='utf-8'?>\n<workbook version='18.1'><datasources>"
        "<datasource caption='Sales' name='federated.sales'>"
        f"<connection class='federated' />{_RAW}{_NET}{''.join(sales)}</datasource>"
        "<datasource caption='Other' name='federated.other'>"
        f"<connection class='federated' />{_RAW}{other}</datasource>"
        "</datasources><worksheets /></workbook>\n"
    )


def _xml(path: Path) -> bytes:
    return etree.tostring(_parse_workbook(str(path)))


def _modify(run_tool: Run, path: Path, formula: str) -> str:
    return run_tool(
        cf.tableau_modify_calculated_field,
        cf.ModifyCalculatedFieldInput,
        filepath=str(path),
        datasource_name="Sales",
        field_name="Net Amount",
        new_formula=formula,
    )


def _refused(run_tool: Run, path: Path, formula: str) -> str:
    """Run a change that must fail; the workbook must stay as it was."""
    before = _xml(path)
    with pytest.raises(ToolFailure) as exc:
        _modify(run_tool, path, formula)
    assert _xml(path) == before
    return str(exc.value)


def _net_formula(path: Path) -> str:
    root = _parse_workbook(str(path)).getroot()
    calc = root.find(
        "datasources/datasource[@name='federated.sales']/"
        "column[@name='[Calculation_1]']/calculation"
    )
    assert calc is not None
    return calc.get("formula", "")


def test_direct_self_reference_is_refused(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    path = write_twb(_twb())
    message = _refused(run_tool, path, "[Net Amount] * 2")
    assert message == "'Net Amount' can't refer to itself: Net Amount → Net Amount."


@pytest.mark.parametrize(
    "stored", ["[Calculation_1] * 0.05", "[federated.sales].[Calculation_1] * 0.05"]
)
def test_reference_through_a_second_field_is_refused(
    write_twb: Callable[[str], Path], run_tool: Run, stored: str
) -> None:
    path = write_twb(_twb(_calc("[Calculation_2]", "Commission", stored)))
    message = _refused(run_tool, path, "[Commission] * 2")
    assert message == (
        "'Net Amount' can't refer to itself: Net Amount → Commission → Net Amount."
    )


_BIN = (
    "<column caption='Net (bin)' datatype='integer' name='[Net (bin)]' "
    "role='dimension' type='ordinal'><calculation class='bin' decimals='0' "
    "formula='[Calculation_1]' peg='0' size='500' /></column>"
)
_GROUP = (
    "<column caption='Net Group' datatype='string' name='[Net (group)]' "
    "role='dimension' type='nominal'>"
    "<calculation class='categorical-bin' column='[Calculation_1]' new-bin='true'>"
    "<bin default-name='false' value='1'><value>1</value></bin></calculation></column>"
)
_SET_LEVEL = (
    "<group caption='Net Set' name='[Net Set]' name-style='unqualified'>"
    "<groupfilter function='member' level='[Calculation_1]' member='1' /></group>"
)
_SET_EXPRESSION = (
    "<group caption='Net Set' name='[Net Set]' name-style='unqualified'>"
    "<groupfilter function='filter' expression='SUM([Calculation_1]) &gt; 100'>"
    "<groupfilter function='level-members' level='[Region]' /></groupfilter></group>"
)


@pytest.mark.parametrize(
    ("built_on", "caption"),
    [
        (_BIN, "Net (bin)"),
        (_GROUP, "Net Group"),
        (_SET_LEVEL, "Net Set"),
        (_SET_EXPRESSION, "Net Set"),
    ],
)
def test_reference_through_a_bin_group_or_set_is_refused(
    write_twb: Callable[[str], Path], run_tool: Run, built_on: str, caption: str
) -> None:
    path = write_twb(_twb(built_on))
    message = _refused(run_tool, path, f"[{caption}] * 2")
    assert message == (
        f"'Net Amount' can't refer to itself: Net Amount → {caption} → Net Amount."
    )


def test_reference_through_another_datasource_is_refused(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    back = _calc("[Calculation_9]", "Back", "[federated.sales].[Calculation_1] + 1")
    path = write_twb(_twb(other=back))
    message = _refused(run_tool, path, "[Other].[Back] * 2")
    assert message == (
        "'Net Amount' can't refer to itself: Net Amount → Back → Net Amount."
    )


def test_unrelated_cycle_doesnt_block_the_change(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    path = write_twb(
        _twb(
            _calc("[Calculation_3]", "Ping", "[Calculation_4] + 1"),
            _calc("[Calculation_4]", "Pong", "[Calculation_3] + 1"),
        )
    )
    _modify(run_tool, path, "[Ping] * 2")
    assert _net_formula(path) == "[Calculation_3] * 2"


def test_unrelated_broken_formula_doesnt_block_the_change(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    path = write_twb(_twb(_calc("[Calculation_5]", "Broken", "SUM([Amount")))
    _modify(run_tool, path, "[Broken] + 1")
    assert _net_formula(path) == "[Calculation_5] + 1"


def _long_chain(first: str) -> list[str]:
    """Fields Step 1 to Step 200, each using the one before; Step 1 uses ``first``."""
    fields = [_calc("[Step_1]", "Step 1", first)]
    fields += [
        _calc(f"[Step_{n}]", f"Step {n}", f"[Step_{n - 1}]") for n in range(2, 201)
    ]
    return fields


def test_long_chain_back_to_the_field_is_refused(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    path = write_twb(_twb(*_long_chain("[Calculation_1]")))
    message = _refused(run_tool, path, "[Step 200]")
    steps = " → ".join(f"Step {n}" for n in range(200, 0, -1))
    assert message == (
        f"'Net Amount' can't refer to itself: Net Amount → {steps} → Net Amount."
    )


def test_long_chain_without_the_field_is_accepted(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    path = write_twb(_twb(*_long_chain("[Amount]")))
    _modify(run_tool, path, "[Step 200]")
    assert _net_formula(path) == "[Step_200]"
