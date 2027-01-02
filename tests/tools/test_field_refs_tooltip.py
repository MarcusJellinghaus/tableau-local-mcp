"""modify_tooltip: the sheet's own datasource first, the long form checked.

A plain ``<Amount>`` resolves in the sheet's datasource. A reference that names its
datasource is checked against it; a field of that datasource is written as the short
form writes it, anything else keeps its field part, without a prefix check, so sets,
``<local-name>`` fields and fields of a datasource without physical fields pass.
"""

from collections.abc import Callable
from pathlib import Path

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from two_datasources import TWO_DATASOURCES_TWB

from tableau_local_mcp import state
from tableau_local_mcp.tools.tooltips import ModifyTooltipInput, modify_tooltip
from tableau_local_mcp.workbook_io import _check_path, _parse_workbook

RunTool = Callable[..., str]

_SALES_OPEN = (
    "<datasource caption='Sales' inline='true' name='federated.a' version='26.3'>"
)

# Sales gets a set and a <local-name> field; a datasource that lists only a
# calculation is added.
_TWB = TWO_DATASOURCES_TWB.replace(
    _SALES_OPEN,
    _SALES_OPEN + "\n      <connection class='federated'><metadata-records>"
    "<metadata-record class='column'><remote-name>raw_x</remote-name>"
    "<local-name>[Raw X]</local-name></metadata-record>"
    "</metadata-records></connection>"
    "\n      <group caption='Set 1' name='[Set 1]' name-style='unqualified' />",
    1,
).replace(
    "  </datasources>\n  <worksheets>",
    "    <datasource caption='Pub' inline='true' name='federated.c' version='26.3'>\n"
    "      <column caption='Calc' datatype='real' name='[Calculation_1]' "
    "role='measure' type='quantitative'>\n"
    "        <calculation class='tableau' formula='1' />\n"
    "      </column>\n"
    "    </datasource>\n"
    "  </datasources>\n  <worksheets>",
    1,
)


def _set(run_tool: RunTool, path: Path, sheet: str, text: str) -> str:
    return run_tool(
        modify_tooltip,
        ModifyTooltipInput,
        file_path=str(path),
        worksheet_name=sheet,
        tooltip_lines=[{"segments": [{"text": text}]}],
    )


def _runs(path: Path, sheet: str) -> list[str]:
    root = state.context.workbooks[_check_path(str(path))].getroot()
    ws = next(w for w in root.iter("worksheet") if w.get("name") == sheet)
    return [run.text or "" for run in ws.iter("run")]


def test_local_workbook_has_the_added_fields() -> None:
    assert _TWB.count("[Set 1]") == 1
    assert _TWB.count("[Raw X]") == 1
    assert _TWB.count("federated.c") == 1


@pytest.mark.parametrize(
    ("sheet", "text", "expected"),
    [
        ("Sheet 2", "<Amount>", "<[federated.b].[sum:Amount:qk]>"),
        ("Sheet 1", "<Amount>", "<[federated.a].[sum:Amount:qk]>"),
        ("Sheet 1", "<[Amount]>", "<[federated.a].[sum:Amount:qk]>"),
        ("Sheet 1", "<Nope>", "<Nope>"),
        ("Sheet 1", "<[Plan].[sum:Amount:qk]>", "<[federated.b].[sum:Amount:qk]>"),
        ("Sheet 1", "<[federated.a].[Amount]>", "<[federated.a].[sum:Amount:qk]>"),
        (
            "Sheet 1",
            "<[federated.a].[attr:Region:nk]>",
            "<[federated.a].[attr:Region:nk]>",
        ),
        ("Sheet 1", "<[federated.a].[Set 1]>", "<[federated.a].[Set 1]>"),
        ("Sheet 1", "<[federated.a].[Raw X]>", "<[federated.a].[Raw X]>"),
        ("Sheet 1", "<[Pub].[sum:Nope:qk]>", "<[federated.c].[sum:Nope:qk]>"),
        ("Sheet 1", "<[Parameters].[Parameter 1]>", "<[Parameters].[Parameter 1]>"),
    ],
    ids=[
        "own_datasource_plan",
        "own_datasource_sales",
        "bracketed_name",
        "unknown_stays_text",
        "caption_of_datasource",
        "long_form_without_prefix",
        "prefix_without_derivation",
        "set",
        "local_name",
        "no_physical_fields",
        "parameter",
    ],
)
def test_tooltip_reference(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    sheet: str,
    text: str,
    expected: str,
) -> None:
    path = write_twb(_TWB)

    _set(run_tool, path, sheet, text)

    assert _runs(path, sheet) == [expected]


@pytest.mark.parametrize(
    "long_form",
    ["<[federated.b].[usr:Target:qk]>", "<[Plan].[usr:Target:qk]>"],
    ids=["internal_datasource_name", "datasource_caption"],
)
def test_tooltip_long_form_by_caption_writes_the_short_forms_reference(
    write_twb: Callable[[str], Path], run_tool: RunTool, long_form: str
) -> None:
    path = write_twb(_TWB)

    run_tool(
        modify_tooltip,
        ModifyTooltipInput,
        file_path=str(path),
        worksheet_name="Sheet 2",
        tooltip_lines=[
            {"segments": [{"text": "<usr:Target:qk>"}]},
            {"segments": [{"text": long_form}]},
        ],
    )

    # usr: on the row-level Target is corrected to sum:
    expected = "<[federated.b].[sum:Calculation_7:qk]>"
    assert [r for r in _runs(path, "Sheet 2") if r.startswith("<")] == [
        expected,
        expected,
    ]


@pytest.mark.parametrize(
    ("text", "message"),
    [
        (
            "<[nope].[sum:Amount:qk]>",
            "Unknown datasource [nope] in [nope].[sum:Amount:qk]."
            " describe_workbook shows the names.",
        ),
        (
            "<[federated.a].[sum:Nope:qk]>",
            "Unknown field [sum:Nope:qk] in datasource 'Sales'."
            " list_fields shows the names.",
        ),
    ],
    ids=["unknown_datasource", "unknown_field"],
)
def test_tooltip_reference_error_changes_nothing(
    write_twb: Callable[[str], Path], run_tool: RunTool, text: str, message: str
) -> None:
    path = write_twb(_TWB)
    before = etree.tostring(_parse_workbook(str(path)))

    with pytest.raises(ToolFailure) as caught:
        _set(run_tool, path, "Sheet 1", text)

    assert str(caught.value) == message
    assert etree.tostring(state.context.workbooks[_check_path(str(path))]) == before
