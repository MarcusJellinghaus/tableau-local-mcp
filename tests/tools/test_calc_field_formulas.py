"""tableau_add_calculated_field resolves its formula and gives each new field its own name."""

import asyncio
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from llm_test_setups import SAMPLE
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from workbook_check import check_workbook

from tableau_local_mcp.models_common import DatasourceSelector
from tableau_local_mcp.tools import calc_fields as cf
from tableau_local_mcp.tools import groups_bins, workbook
from tableau_local_mcp.workbook_io import _parse_workbook

DS = "federated.07fu49913oy1311csguh715cu05l"
_HINT = "A ] inside a name is written ]], e.g. [Size [cm]]]."
_DEMO = "<datasource caption='demo' inline='true'"
_SET = (
    "<group caption='Core markets' name='[Core markets]' name-style='unqualified' "
    "user:ui-builder='filter-group'>"
    "<groupfilter function='member' level='[Region]' member='&quot;West&quot;' />"
    "</group><extract count"
)
_PARAMETERS = """
<datasource hasconnection='false' inline='true' name='Parameters' version='18.1'>
  <aliases enabled='yes' />
  <column caption='Rate' datatype='real' name='[Parameter 1]' param-domain-type='any'
          role='measure' type='quantitative' value='0.19'>
    <calculation class='tableau' formula='0.19' />
  </column>
</datasource>
"""
_TARGETS = """
<datasource caption='Targets' inline='true' name='federated.targets' version='18.1'>
  <column caption='Goal' datatype='real' name='[Calculation_2]' role='measure'
          type='quantitative'><calculation class='tableau' formula='1000' /></column>
  <column datatype='real' name='[Target]' role='measure' type='quantitative' />
</datasource>
"""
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
        cf.tableau_add_calculated_field,
        cf.AddCalculatedFieldInput,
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


def _save(path: Path) -> None:
    reply = asyncio.run(
        workbook.tableau_save_workbook(
            workbook.SaveWorkbookInput(filepath=str(path), create_backup=False)
        )
    )
    assert reply.startswith("Workbook saved"), reply


def test_formula_using_a_new_field_gets_its_internal_name(
    sample: Callable[..., Path], run_tool: Run
) -> None:
    path = sample()
    first = _add(run_tool, path, "Amount incl. VAT", "[Amount] * 1.19")
    reply = _add(
        run_tool,
        path,
        "Large order",
        'IF [Amount incl. VAT] > 1000 THEN "large" ELSE "small" END',
        datatype="string",
    )

    assert "- **Internal:** `[Calculation_Amount_incl__VAT]`" in first, first
    assert _formula(path, "Amount incl. VAT") == "[Amount] * 1.19"
    expected = 'IF [Calculation_Amount_incl__VAT] > 1000 THEN "large" ELSE "small" END'
    assert _formula(path, "Large order") == expected
    assert reply == (
        "Successfully added calculated field to datasource 'demo':\n\n"
        "- **Name:** Large order\n"
        "- **Internal:** `[Calculation_Large_order]`\n"
        f"- **Formula:** `{expected}`\n"
        "- **Type:** string\n\n"
        "**Important:** Call `tableau_save_workbook` to persist this change to disk."
    )
    _save(path)
    assert check_workbook(path, SAMPLE) == []


def test_unknown_field_is_refused(sample: Callable[..., Path], run_tool: Run) -> None:
    path = sample()
    message = _refused(run_tool, path, "Double", "[Revenue] * 2")
    assert message == "Unknown field [Revenue] in datasource 'demo'."


def test_unclosed_bracket_is_refused(
    sample: Callable[..., Path], run_tool: Run
) -> None:
    path = sample()
    message = _refused(run_tool, path, "Total", "SUM([Amount")
    assert message == f"Unclosed bracket at position 5 of the formula. {_HINT}"


def test_number_of_records_suggests_the_row_count(
    sample: Callable[..., Path], run_tool: Run
) -> None:
    path = sample()
    message = _refused(run_tool, path, "Rows", "SUM([Number of Records])")
    assert message == (
        "Unknown field [Number of Records] in datasource 'demo'. "
        "For the number of rows write COUNT([demo.csv])."
    )


@pytest.mark.parametrize(
    ("names", "internal"),
    [
        (("Größe", "Grüße"), ["[Calculation_Gr__e]", "[Calculation_Gr__e_2]"]),
        (("A+B", "A-B"), ["[Calculation_A_B]", "[Calculation_A_B_2]"]),
    ],
)
def test_names_that_sanitize_alike_get_different_internal_names(
    sample: Callable[..., Path],
    run_tool: Run,
    names: tuple[str, str],
    internal: list[str],
) -> None:
    path = sample()
    replies = [_add(run_tool, path, name, "[Amount] * 2") for name in names]

    assert [_column(path, name).get("name") for name in names] == internal
    for reply, name in zip(replies, internal, strict=True):
        assert f"- **Internal:** `{name}`" in reply, reply
    _save(path)
    assert check_workbook(path, SAMPLE) == []


_OTHER_END = "Use a different name."
_CALCULATED_END = (
    "Use a different name or change its formula with tableau_modify_calculated_field."
)


@pytest.mark.parametrize(
    ("name", "end"),
    [
        ("Core markets", _OTHER_END),
        ("core markets", _OTHER_END),
        ("Amount incl. vat", _CALCULATED_END),
    ],
)
def test_used_caption_or_set_name_is_refused(
    sample: Callable[..., Path], run_tool: Run, name: str, end: str
) -> None:
    path = sample(("<extract count", _SET))
    _add(run_tool, path, "Amount incl. VAT", "[Amount] * 1.19")

    message = _refused(run_tool, path, name, "[Amount] * 2")

    assert message == (
        f"A field named '{name}' already exists in datasource 'demo'. {end}"
    )


def test_set_can_be_used_in_a_formula(
    sample: Callable[..., Path], run_tool: Run
) -> None:
    path = sample(("<extract count", _SET))
    _add(run_tool, path, "In core", "IF [core markets] THEN 1 ELSE 0 END")
    assert _formula(path, "In core") == "IF [Core markets] THEN 1 ELSE 0 END"


def test_field_name_in_a_string_and_a_comment_stays_unchanged(
    sample: Callable[..., Path], run_tool: Run
) -> None:
    path = sample()
    formula = (
        "// [Revenue] is not a field\n"
        "IF [amount] > 1 THEN '[Revenue]' ELSE \"[Region]\" END /* [x] */"
    )
    _add(run_tool, path, "Label", formula, datatype="string")

    assert _formula(path, "Label") == (
        "// [Revenue] is not a field\n"
        "IF [Amount] > 1 THEN '[Revenue]' ELSE \"[Region]\" END /* [x] */"
    )


def test_parameter_and_field_of_a_second_datasource(
    sample: Callable[..., Path], run_tool: Run
) -> None:
    path = sample((_DEMO, _PARAMETERS + _TARGETS + _DEMO))
    reply = _add(
        run_tool,
        path,
        "Gap",
        "[Targets].[Goal] - [Amount] * [Parameters].[Rate] + [Targets].[Target]",
        datasource_name="demo",
    )

    expected = (
        "[federated.targets].[Calculation_2] - [Amount] * [Parameters].[Parameter 1]"
        " + [federated.targets].[Target]"
    )
    assert _formula(path, "Gap") == expected
    assert f"- **Formula:** `{expected}`" in reply, reply


def test_bare_parameter_name_is_refused(
    sample: Callable[..., Path], run_tool: Run
) -> None:
    path = sample((_DEMO, _PARAMETERS + _DEMO))
    before = _xml(path)
    with pytest.raises(ToolFailure) as exc:
        _add(run_tool, path, "Tax", "[Amount] * [Rate]", datasource_name="demo")
    assert str(exc.value) == "[Rate] is a parameter: write [Parameters].[Rate]."
    assert _xml(path) == before


def test_datasource_without_physical_fields_writes_unknown_references_with_warning(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    path = write_twb(_PUBLISHED_TWB)
    reply = _add(run_tool, path, "Twice", "[Profit Ratio] * [Sales]")

    assert _formula(path, "Twice", "sqlproxy.pub") == "[Calculation_9] * [Sales]"
    assert reply == (
        "Successfully added calculated field to datasource 'Published':\n\n"
        "- **Name:** Twice\n"
        "- **Internal:** `[Calculation_Twice]`\n"
        "- **Formula:** `[Calculation_9] * [Sales]`\n"
        "- **Type:** real\n"
        "- **Warning:** Not checked, because their datasource lists no fields: "
        "[Sales]. They are written as given.\n\n"
        "**Important:** Call `tableau_save_workbook` to persist this change to disk."
    )


def _listed(run_tool: Run, path: Path) -> str:
    return run_tool(
        cf.tableau_list_calculated_fields, DatasourceSelector, filepath=str(path)
    )


def test_listed_formula_uses_captions_and_works_as_input(
    sample: Callable[..., Path], run_tool: Run
) -> None:
    path = sample()
    _add(run_tool, path, "Amount incl. VAT", "[Amount] * 1.19")
    _add(
        run_tool,
        path,
        "Large order",
        'IF [Amount incl. VAT] > 1000 THEN "large" ELSE "small" END',
        datatype="string",
    )

    shown = 'IF [Amount incl. VAT] > 1000 THEN "large" ELSE "small" END'
    listed = _listed(run_tool, path)
    assert f"### Large order\n- **Type:** string\n- **Formula:** `{shown}`" in listed

    _add(run_tool, path, "Large order again", shown, datatype="string")
    assert _formula(path, "Large order again") == _formula(path, "Large order")


def test_listed_bin_formula_uses_the_caption(
    sample: Callable[..., Path], run_tool: Run
) -> None:
    path = sample()
    _add(run_tool, path, "Amount incl. VAT", "[Amount] * 1.19")
    run_tool(
        groups_bins.tableau_add_bin,
        groups_bins.AddBinInput,
        filepath=str(path),
        field_name="Amount incl. VAT",
        bin_size=100,
    )
    assert _formula(path, "Amount incl. VAT (bin)") == "[Calculation_Amount_incl__VAT]"

    listed = _listed(run_tool, path)
    assert (
        "### Amount incl. VAT (bin)\n- **Type:** integer\n"
        "- **Formula:** `[Amount incl. VAT]`"
    ) in listed
    assert "[Calculation_Amount_incl__VAT]" not in listed
