"""tableau_add_table_calculation resolves its formula and names new fields like calc fields."""

import asyncio
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from llm_test_setups import SAMPLE
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from workbook_check import check_workbook

from tableau_local_mcp.tools import calc_fields as cf
from tableau_local_mcp.tools import field_organization as fo
from tableau_local_mcp.tools import workbook
from tableau_local_mcp.workbook_io import _parse_workbook

DS = "federated.07fu49913oy1311csguh715cu05l"
# A field whose stored name holds an escaped ]
_SIZE = (
    "<column caption='Size [cm]' datatype='real' name='[Size [cm]]]' role='measure' "
    "type='quantitative'><calculation class='tableau' formula='1' /></column>"
    "<extract count"
)
# A datasource that lists only a calculation, as a published one does
_PUBLISHED_TWB = """<?xml version='1.0' encoding='utf-8'?>
<workbook version='18.1'>
  <datasources>
    <datasource caption='Published' name='sqlproxy.pub'>
      <connection class='sqlproxy' />
      <column caption='Profit Ratio' datatype='real' name='[Calculation_9]' role='measure'
              type='quantitative'><calculation class='tableau' formula='1' /></column>
    </datasource>
  </datasources>
  <worksheets />
</workbook>
"""

Run = Callable[..., str]


def _add(run_tool: Run, path: Path, name: str, formula: str, **more: Any) -> str:
    return run_tool(
        fo.tableau_add_table_calculation,
        fo.AddTableCalculationInput,
        filepath=str(path),
        field_name=name,
        formula=formula,
        **more,
    )


def _xml(path: Path) -> bytes:
    return etree.tostring(_parse_workbook(str(path)))


def _column(path: Path, caption: str, ds: str = DS) -> etree._Element:
    root = _parse_workbook(str(path)).getroot()
    columns = root.findall(f"datasources/datasource[@name='{ds}']/column")
    found = [c for c in columns if c.get("caption") == caption]
    assert len(found) == 1, [c.get("caption") for c in columns]
    return found[0]


def _formula(path: Path, caption: str, ds: str = DS) -> str:
    calc = _column(path, caption, ds).find("calculation")
    assert calc is not None
    return calc.get("formula", "")


def _refused(run_tool: Run, path: Path, name: str, formula: str) -> str:
    """Run an add that must fail; the workbook must stay as it was."""
    before = _xml(path)
    with pytest.raises(ToolFailure) as exc:
        _add(run_tool, path, name, formula)
    assert _xml(path) == before
    return str(exc.value)


def _save_and_check(path: Path) -> None:
    reply = asyncio.run(
        workbook.tableau_save_workbook(
            workbook.SaveWorkbookInput(filepath=str(path), create_backup=False)
        )
    )
    assert reply.startswith("Workbook saved"), reply
    assert check_workbook(path, SAMPLE) == []


def test_unknown_field_is_refused(sample: Callable[..., Path], run_tool: Run) -> None:
    path = sample()
    message = _refused(run_tool, path, "Running", "RUNNING_SUM(SUM([Revenue]))")
    assert message == "Unknown field [Revenue] in datasource 'demo'."


def test_formula_is_stored_with_internal_names(
    sample: Callable[..., Path], run_tool: Run
) -> None:
    path = sample()
    run_tool(
        cf.tableau_add_calculated_field,
        cf.AddCalculatedFieldInput,
        filepath=str(path),
        field_name="Amount incl. VAT",
        formula="[Amount] * 1.19",
    )
    reply = _add(
        run_tool, path, "Running", "RUNNING_SUM(SUM([amount incl. VAT])) + [Amount]"
    )

    expected = "RUNNING_SUM(SUM([Calculation_Amount_incl__VAT])) + [Amount]"
    assert _formula(path, "Running") == expected
    assert _column(path, "Running").get("name") == "[Calculation_Running]"
    assert reply == (
        "✅ Created table calculation **Running**\n\n"
        "**Internal:** `[Calculation_Running]`\n"
        f"**Formula:** `{expected}`\n"
        "\n**Important:** Call `tableau_save_workbook` to persist."
    )
    _save_and_check(path)


def test_physical_field_formula_stays_as_given(
    sample: Callable[..., Path], run_tool: Run
) -> None:
    path = sample()
    reply = _add(run_tool, path, "Running", "RUNNING_SUM(SUM([Amount]))")

    assert _formula(path, "Running") == "RUNNING_SUM(SUM([Amount]))"
    assert "**Internal:** `[Calculation_Running]`\n" in reply, reply


def test_datasource_without_physical_fields_writes_unknown_references_with_warning(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    path = write_twb(_PUBLISHED_TWB)
    reply = _add(run_tool, path, "Running", "RUNNING_SUM([Profit Ratio] * [Sales])")

    expected = "RUNNING_SUM([Calculation_9] * [Sales])"
    assert _formula(path, "Running", "sqlproxy.pub") == expected
    assert reply == (
        "✅ Created table calculation **Running**\n\n"
        "**Internal:** `[Calculation_Running]`\n"
        f"**Formula:** `{expected}`\n"
        "**Warning:** Not checked, because their datasource lists no fields: "
        "[Sales]. They are written as given.\n"
        "\n**Important:** Call `tableau_save_workbook` to persist."
    )


@pytest.mark.parametrize(
    ("names", "internal"),
    [
        (("A B", "A_B"), ["[Calculation_A_B]", "[Calculation_A_B_2]"]),
        (("Size [cm]",), ["[Calculation_Size__cm_]"]),
    ],
)
def test_names_that_sanitize_alike_get_different_internal_names(
    sample: Callable[..., Path],
    run_tool: Run,
    names: tuple[str, ...],
    internal: list[str],
) -> None:
    path = sample()
    replies = [
        _add(run_tool, path, name, "RUNNING_SUM(SUM([Amount]))") for name in names
    ]

    assert [_column(path, name).get("name") for name in names] == internal
    for reply, name in zip(replies, internal, strict=True):
        assert f"**Internal:** `{name}`\n" in reply, reply
    _save_and_check(path)


def test_table_calculation_and_calculated_field_names_do_not_clash(
    sample: Callable[..., Path], run_tool: Run
) -> None:
    path = sample()
    run_tool(
        cf.tableau_add_calculated_field,
        cf.AddCalculatedFieldInput,
        filepath=str(path),
        field_name="TC RT",
        formula="[Amount] * 2",
    )
    _add(run_tool, path, "RT", "RUNNING_SUM(SUM([TC RT]))")

    assert _column(path, "TC RT").get("name") == "[Calculation_TC_RT]"
    assert _column(path, "RT").get("name") == "[Calculation_RT]"
    assert _formula(path, "RT") == "RUNNING_SUM(SUM([Calculation_TC_RT]))"
    _save_and_check(path)


@pytest.mark.parametrize(
    ("name", "end"),
    [
        ("Amount", "Use a different name."),
        ("amount", "Use a different name."),
        (
            "size [CM]",
            "Use a different name or change its formula with "
            "tableau_modify_calculated_field.",
        ),
    ],
)
def test_name_of_a_physical_or_calculated_field_is_refused(
    sample: Callable[..., Path], run_tool: Run, name: str, end: str
) -> None:
    path = sample(("<extract count", _SIZE))
    message = _refused(run_tool, path, name, "RUNNING_SUM(SUM([Amount]))")
    assert message == (
        f"A field named '{name}' already exists in datasource 'demo'. {end}"
    )


@pytest.mark.parametrize("name", ["", "   "])
def test_blank_name_is_refused(
    sample: Callable[..., Path], run_tool: Run, name: str
) -> None:
    path = sample()
    message = _refused(run_tool, path, name, "RUNNING_SUM(SUM([Amount]))")
    assert message == "A field name can't be blank."


def test_padded_name_is_stored_without_outer_spaces(
    sample: Callable[..., Path], run_tool: Run
) -> None:
    path = sample()
    reply = _add(run_tool, path, "  Running total  ", "RUNNING_SUM(SUM([Amount]))")

    assert _column(path, "Running total").get("name") == "[Calculation_Running_total]"
    assert reply.startswith("✅ Created table calculation **Running total**\n"), reply


def test_addressing_with_a_bracket_in_the_name_writes_the_stored_name(
    sample: Callable[..., Path], run_tool: Run
) -> None:
    path = sample(("<extract count", _SIZE))
    _add(
        run_tool,
        path,
        "Running",
        "RUNNING_SUM(SUM([Amount]))",
        addressing="Size [cm]",
    )

    table_calc = _column(path, "Running").find("calculation/table-calc")
    assert table_calc is not None
    assert table_calc.get("ordering-field") == f"[{DS}].[Size [cm]]]"
    _save_and_check(path)
