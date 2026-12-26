"""tableau_modify_calculated_field changes a field's formula and keeps everything else."""

import asyncio
import copy
from collections.abc import Callable
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

import pytest
from llm_test_setups import SAMPLE
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from workbook_check import check_workbook

from tableau_local_mcp.tools import calc_fields as cf
from tableau_local_mcp.tools import workbook
from tableau_local_mcp.workbook_io import _parse_workbook

DS = "federated.07fu49913oy1311csguh715cu05l"
_NET = "[Calculation_0000000000000000001]"
_HINT = "A ] inside a name is written ]], e.g. [Size [cm]]]."
_SAVE = "**Important:** Call `tableau_save_workbook` to persist this change to disk."
_SET = (
    "<group caption='{caption}' name='[Core markets]' name-style='unqualified' "
    "user:ui-builder='filter-group'>"
    "<groupfilter function='member' level='[Region]' member='&quot;West&quot;' />"
    "</group>"
)
_BIN = (
    "<column caption='Amount (bin)' datatype='integer' name='[Amount (bin)]' "
    "role='dimension' type='ordinal'>"
    "<calculation class='bin' decimals='0' formula='[Amount]' peg='0' size='500' />"
    "</column>"
)
_GROUP = (
    "<column caption='Region Group' datatype='string' name='[Region (group)]' "
    "role='dimension' type='nominal'>"
    "<calculation class='categorical-bin' column='[Region]' new-bin='true'>"
    "<bin default-name='false' value='&quot;W&quot;'><value>&quot;West&quot;</value>"
    "</bin></calculation></column>"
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


def _calc(
    name: str,
    caption: str,
    formula: str,
    datatype: str = "real",
    more: str = "",
    inner: str = "",
) -> str:
    """Write the column of a calculated field: numbers are measures, the rest dimensions."""
    kind = "role='dimension' type='nominal'"
    if datatype in ("integer", "real"):
        kind = "role='measure' type='quantitative'"
    text = escape(formula, {"'": "&apos;", '"': "&quot;", "\n": "&#10;"})
    return (
        f"<column caption='{caption}' datatype='{datatype}' name='{name}' {kind}{more}>"
        f"<calculation class='tableau' formula='{text}'>{inner}</calculation></column>"
    )


def _fields(*columns: str) -> tuple[str, str]:
    """Return the replacement that adds fields to the datasource."""
    return "<extract count", "".join(columns) + "<extract count"


def _net_amount_in_use(name: str) -> list[tuple[str, str]]:
    """Net Amount with this internal name: on Sheet 1, in Commission and in a filter."""
    net = _calc(name, "Net Amount", "[Amount] / 1.19")
    commission = _calc("[Calculation_2]", "Commission", f"{name} * 0.05")
    bare = name[1:-1]
    instance = (
        f"<column-instance column='{name}' derivation='Sum' "
        f"name='[sum:{bare}:qk]' pivot='key' type='quantitative' />"
    )
    data_filter = (
        f"<filter class='categorical' column='{name}'>"
        f"<groupfilter function='member' level='{name}' member='1' /></filter>"
    )
    end = "</datasource-dependencies>"
    return [
        _fields(net, commission),
        (end, net + instance + end),
        ("<cols />", f"<cols>[{DS}].[sum:{bare}:qk]</cols>"),
        ("<object-graph>", f"{data_filter}<object-graph>"),
    ]


def _modify(run_tool: Run, path: Path, name: str, formula: str, **more: Any) -> str:
    return run_tool(
        cf.tableau_modify_calculated_field,
        cf.ModifyCalculatedFieldInput,
        filepath=str(path),
        field_name=name,
        new_formula=formula,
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


def _shape(elem: etree._Element) -> list[tuple[str, dict[str, str], str | None]]:
    """Tag, attributes and text of an element and everything in it, in document order."""
    return [
        (str(e.tag), {str(k): str(v) for k, v in e.attrib.items()}, e.text)
        for e in elem.iter()
    ]


def _refused(run_tool: Run, path: Path, name: str, formula: str, **more: Any) -> str:
    """Run a change that must fail; the workbook must stay as it was."""
    before = _xml(path)
    with pytest.raises(ToolFailure) as exc:
        _modify(run_tool, path, name, formula, **more)
    assert _xml(path) == before
    message = str(exc.value)
    assert not message.startswith("Error:"), message
    return message


def _save(path: Path) -> None:
    reply = asyncio.run(
        workbook.tableau_save_workbook(
            workbook.SaveWorkbookInput(filepath=str(path), create_backup=False)
        )
    )
    assert reply.startswith("Workbook saved"), reply


@pytest.mark.parametrize("name", ["[Net Amount]", _NET])
def test_used_field_gets_the_new_formula_and_keeps_its_name(
    sample: Callable[..., Path], run_tool: Run, name: str
) -> None:
    path = sample(*_net_amount_in_use(name))

    reply = _modify(run_tool, path, "Net Amount", "[Amount] / 1.07")

    assert _column(path, "Net Amount").get("name") == name
    assert _formula(path, "Net Amount") == "[Amount] / 1.07"
    assert _formula(path, "Commission") == f"{name} * 0.05"
    assert reply == (
        "Changed calculated field 'Net Amount' in datasource 'demo':\n\n"
        f"- **Internal:** `{name}`\n"
        "- **Old formula:** `[Amount] / 1.19`\n"
        "- **New formula:** `[Amount] / 1.07`\n"
        "- **Type:** real\n\n"
        f"{_SAVE}"
    )
    _save(path)
    assert check_workbook(path, SAMPLE) == []


@pytest.mark.parametrize(
    "field_name", ["Net Amount", _NET, "net amount", _NET.lower(), "  Net Amount "]
)
def test_field_is_found_by_caption_or_internal_name(
    sample: Callable[..., Path], run_tool: Run, field_name: str
) -> None:
    path = sample(_fields(_calc(_NET, "Net Amount", "[Amount] / 1.19")))
    _modify(run_tool, path, field_name, "[Amount] / 1.07")
    assert _formula(path, "Net Amount") == "[Amount] / 1.07"


@pytest.mark.parametrize(
    ("caption", "other"),
    [("Amount", ""), ("Core markets", _SET.format(caption="Core markets"))],
)
def test_calculated_field_wins_over_a_raw_field_or_set_of_its_caption(
    sample: Callable[..., Path], run_tool: Run, caption: str, other: str
) -> None:
    path = sample(_fields(_calc("[Calculation_5]", caption, "1"), other))
    _modify(run_tool, path, caption, "2")
    assert _formula(path, caption) == "2"


def test_two_calculated_fields_with_one_caption_are_refused(
    sample: Callable[..., Path], run_tool: Run
) -> None:
    path = sample(
        _fields(
            _calc("[Calculation_21]", "Twin", "1"),
            _calc("[Calculation_22]", "Twin", "2"),
        )
    )
    message = _refused(run_tool, path, "Twin", "3")
    assert message == (
        "'Twin' matches several calculated fields in datasource 'demo': "
        "[Calculation_21], [Calculation_22]. Use the internal name."
    )

    _modify(run_tool, path, "[Calculation_22]", "3")
    root = _parse_workbook(str(path)).getroot()
    columns = root.findall(f"datasources/datasource[@name='{DS}']/column")
    formulas = {
        c.get("name"): calc.get("formula")
        for c in columns
        if c.get("caption") == "Twin"
        for calc in c.findall("calculation")
    }
    assert formulas == {"[Calculation_21]": "1", "[Calculation_22]": "3"}


def test_other_settings_of_the_field_stay(
    sample: Callable[..., Path], run_tool: Run
) -> None:
    desc = "<desc><formatted-text><run>Without VAT</run></formatted-text></desc>"
    column = _calc(
        _NET,
        "Net Amount",
        "[Amount] / 1.19",
        more=" default-format='n#,##0.00' hidden='true'",
    ).replace("</column>", f"{desc}</column>")
    path = sample(_fields(column))
    expected = copy.deepcopy(_column(path, "Net Amount"))
    expected_calc = expected.find("calculation")
    assert expected_calc is not None
    expected_calc.set("formula", "[Amount] / 1.07")

    _modify(run_tool, path, "Net Amount", "[Amount] / 1.07")

    assert _shape(_column(path, "Net Amount")) == _shape(expected)


def test_table_calculation_keeps_its_addressing(
    sample: Callable[..., Path], run_tool: Run
) -> None:
    table_calc = "<table-calc ordering-field='[Region]' ordering-type='Field' />"
    column = _calc(
        "[Calculation_6]", "Running", "RUNNING_SUM(SUM([Amount]))", inner=table_calc
    )
    path = sample(_fields(column))

    _modify(run_tool, path, "Running", "RUNNING_AVG(SUM([Amount]))")

    calc = _column(path, "Running").find("calculation")
    assert calc is not None
    assert calc.get("formula") == "RUNNING_AVG(SUM([Amount]))"
    assert [_shape(child) for child in calc] == [
        [("table-calc", {"ordering-field": "[Region]", "ordering-type": "Field"}, None)]
    ]


def test_references_by_caption_are_written_by_internal_name(
    sample: Callable[..., Path], run_tool: Run
) -> None:
    path = sample(*_net_amount_in_use(_NET))

    reply = _modify(run_tool, path, "Commission", "[Net Amount] * 0.1")

    assert _formula(path, "Commission") == f"{_NET} * 0.1"
    assert "- **New formula:** `[Net Amount] * 0.1`\n" in reply, reply
    assert "- **Old formula:** `[Net Amount] * 0.05`\n" in reply, reply


@pytest.mark.parametrize(
    ("formula", "expected"),
    [
        ("[Revenue] * 2", "Unknown field [Revenue] in datasource 'demo'."),
        ("SUM([Amount", f"Unclosed bracket at position 5 of the formula. {_HINT}"),
    ],
)
def test_formula_that_cant_be_resolved_is_refused(
    sample: Callable[..., Path], run_tool: Run, formula: str, expected: str
) -> None:
    path = sample(_fields(_calc(_NET, "Net Amount", "[Amount] / 1.19")))
    assert _refused(run_tool, path, "Net Amount", formula) == expected


def test_unknown_field_is_refused(sample: Callable[..., Path], run_tool: Run) -> None:
    path = sample()
    message = _refused(run_tool, path, "Revenue", "1")
    assert message == "Unknown field 'Revenue' in datasource 'demo'."


@pytest.mark.parametrize(
    "field_name", ["Region", "[Region]", "Amount (bin)", "Region Group", "Core markets"]
)
def test_field_that_isnt_a_calculated_field_is_refused(
    sample: Callable[..., Path], run_tool: Run, field_name: str
) -> None:
    path = sample(_fields(_BIN, _GROUP, _SET.format(caption="Core markets")))
    message = _refused(run_tool, path, field_name, "1")
    assert message == (
        f"'{field_name}' in datasource 'demo' isn't a calculated field; only a "
        "calculated field's formula can be changed."
    )


@pytest.mark.parametrize(("current", "new"), [("integer", "real"), ("real", "integer")])
def test_datatype_changes_between_integer_and_real(
    sample: Callable[..., Path], run_tool: Run, current: str, new: str
) -> None:
    path = sample(_fields(_calc(_NET, "Count", "1", datatype=current)))

    reply = _modify(run_tool, path, "Count", "2", new_datatype=new)

    column = _column(path, "Count")
    assert column.get("datatype") == new
    assert (column.get("role"), column.get("type")) == ("measure", "quantitative")
    assert f"- **Type:** {current} → {new}\n" in reply, reply


@pytest.mark.parametrize("new_datatype", ["real", None])
def test_unchanged_datatype_is_shown_as_stored(
    sample: Callable[..., Path], run_tool: Run, new_datatype: str | None
) -> None:
    path = sample(_fields(_calc(_NET, "Net Amount", "[Amount] / 1.19")))
    reply = _modify(
        run_tool, path, "Net Amount", "[Amount] / 1.07", new_datatype=new_datatype
    )
    assert _column(path, "Net Amount").get("datatype") == "real"
    assert "- **Type:** real\n" in reply, reply


def test_other_datatype_change_is_refused(
    sample: Callable[..., Path], run_tool: Run
) -> None:
    path = sample(_fields(_calc(_NET, "Net Amount", "[Amount] / 1.19")))
    message = _refused(
        run_tool, path, "Net Amount", "STR([Amount])", new_datatype="string"
    )
    assert message == (
        "'Net Amount' is real; only a change between integer and real is possible. "
        "To make it string: if the field isn't used, remove it and add it again; if "
        "it is used, add a new field and swap it in."
    )


def test_same_formula_as_before_is_accepted(
    sample: Callable[..., Path], run_tool: Run
) -> None:
    path = sample(_fields(_calc(_NET, "Net Amount", "[Amount] / 1.19")))
    reply = _modify(run_tool, path, "Net Amount", "[Amount] / 1.19")
    assert _formula(path, "Net Amount") == "[Amount] / 1.19"
    assert "- **New formula:** `[Amount] / 1.19`\n" in reply, reply


def test_datasource_without_physical_fields_gives_a_warning(
    write_twb: Callable[[str], Path], run_tool: Run
) -> None:
    path = write_twb(_PUBLISHED_TWB)

    reply = _modify(run_tool, path, "Profit Ratio", "[Sales] * 2")

    assert _formula(path, "Profit Ratio", "sqlproxy.pub") == "[Sales] * 2"
    assert reply == (
        "Changed calculated field 'Profit Ratio' in datasource 'Published':\n\n"
        "- **Internal:** `[Calculation_9]`\n"
        "- **Old formula:** `1`\n"
        "- **New formula:** `[Sales] * 2`\n"
        "- **Type:** real\n"
        "- **Warning:** Not checked, because their datasource lists no fields: "
        "[Sales]. They are written as given.\n\n"
        f"{_SAVE}"
    )
