"""tableau_set_tooltip: font checks and one tooltip per pane."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from schema_cases.schema_case import BASE_TWB, COPIES_TWB

from tableau_local_mcp import state
from tableau_local_mcp.tools.tooltips import (
    ListTooltipsInput,
    SetTooltipInput,
    tableau_list_tooltips,
    tableau_set_tooltip,
)
from tableau_local_mcp.workbook_io import _check_path, _parse_workbook

RunTool = Callable[..., str]


def _set(run_tool: RunTool, path: Path, segment: dict[str, Any]) -> str:
    return run_tool(
        tableau_set_tooltip,
        SetTooltipInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        tooltip_lines=[{"segments": [segment]}],
    )


@pytest.mark.parametrize(
    ("segment", "message"),
    [
        ({"text": "Region", "fontcolor": "red"}, "^Color 'red'"),
        ({"text": "Region", "fontsize": "9pt"}, "9pt"),
    ],
    ids=["fontcolor_name", "fontsize_unit"],
)
def test_bad_font_is_an_error_and_changes_nothing(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    segment: dict[str, Any],
    message: str,
) -> None:
    path = write_twb(BASE_TWB)
    before = etree.tostring(_parse_workbook(str(path)))

    with pytest.raises(ToolFailure, match=message):
        _set(run_tool, path, segment)

    assert etree.tostring(state.context.workbooks[_check_path(str(path))]) == before


def test_set_tooltip_on_unknown_worksheet_lists_the_worksheets(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)

    with pytest.raises(ToolFailure) as caught:
        run_tool(
            tableau_set_tooltip,
            SetTooltipInput,
            filepath=str(path),
            worksheet_name="Nope",
            tooltip_lines=[{"segments": [{"text": "x"}]}],
        )

    assert str(caught.value) == (
        "Worksheet 'Nope' not found.\n\nAvailable worksheets: Sheet 1, Sheet 2"
    )


def test_list_tooltips_of_unknown_worksheet_lists_the_worksheets(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)

    with pytest.raises(
        ToolFailure,
        match=r"^Worksheet 'Nope' not found\. Available: Sheet 1, Sheet 2$",
    ):
        run_tool(
            tableau_list_tooltips,
            ListTooltipsInput,
            filepath=str(path),
            worksheet_name="Nope",
        )


def test_setting_twice_leaves_one_tooltip(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    assert _set(run_tool, path, {"text": "first"}).startswith("✅ Added new")

    reply = _set(run_tool, path, {"text": "second"})

    assert reply.startswith("✅ Replaced existing"), reply
    root = state.context.workbooks[_check_path(str(path))].getroot()
    runs = root.xpath("//worksheet[@name='Sheet 1']//customized-tooltip//run/text()")
    assert runs == ["second"]


# Sheet 1 with a second pane that holds the sheet's tooltip
_TOOLTIP_IN_SECOND_PANE = BASE_TWB.replace(
    "          </pane>\n        </panes>",
    "          </pane>\n"
    "          <pane id='1' selection-relaxation-option='selection-relaxation-allow'>\n"
    "            <view>\n              <breakdown value='auto' />\n            </view>\n"
    "            <mark class='Bar' />\n"
    "            <customized-tooltip>\n"
    "              <formatted-text><run>old</run></formatted-text>\n"
    "            </customized-tooltip>\n"
    "          </pane>\n        </panes>",
    1,
)


def test_tooltip_in_second_pane_is_replaced_there(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    schema_errors: Callable[[Path], list[str]],
) -> None:
    """A sheet's tooltip in any pane is replaced where it is, not added to pane 0."""
    assert _TOOLTIP_IN_SECOND_PANE != BASE_TWB
    path = write_twb(_TOOLTIP_IN_SECOND_PANE)

    reply = _set(run_tool, path, {"text": "new"})

    assert reply.startswith("✅ Replaced existing"), reply
    root = state.context.workbooks[_check_path(str(path))].getroot()
    panes = root.findall(".//worksheet[@name='Sheet 1']/table/panes/pane")
    assert [p.find("customized-tooltip") is not None for p in panes] == [False, True]
    runs = root.xpath("//worksheet[@name='Sheet 1']//customized-tooltip//run/text()")
    assert runs == ["new"]
    assert schema_errors(path) == []


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("<Threshold>", "<Threshold>"),
        ("<Goal>", "<[federated.targets].[usr:Calculation_2:qk]>"),
        ("<Units>", "<[federated.sales].[sum:Units:qk]>"),
    ],
    ids=["parameter_copy_stays_text", "copy_resolves_to_owner", "direct_column_first"],
)
def test_tooltip_resolves_own_fields_only(
    write_twb: Callable[[str], Path], run_tool: RunTool, text: str, expected: str
) -> None:
    """Field references resolve to a datasource's own fields, never to copies."""
    path = write_twb(COPIES_TWB)

    reply = _set(run_tool, path, {"text": text})

    assert reply.startswith("✅ Added new"), reply
    root = state.context.workbooks[_check_path(str(path))].getroot()
    runs = root.xpath("//worksheet[@name='Sheet 1']//customized-tooltip//run/text()")
    assert runs == [expected]
