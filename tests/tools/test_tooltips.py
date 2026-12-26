"""tableau_set_tooltip: font checks and one tooltip per pane."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from schema_cases.schema_case import BASE_TWB, COPIES_TWB

from tableau_local_mcp import state
from tableau_local_mcp.tools.tooltips import SetTooltipInput, tableau_set_tooltip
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
    "segment",
    [
        {"text": "Region", "fontcolor": "red"},
        {"text": "Region", "fontsize": "9pt"},
    ],
    ids=["fontcolor_name", "fontsize_unit"],
)
def test_bad_font_is_an_error_and_changes_nothing(
    write_twb: Callable[[str], Path], run_tool: RunTool, segment: dict[str, Any]
) -> None:
    path = write_twb(BASE_TWB)
    before = etree.tostring(_parse_workbook(str(path)))

    reply = _set(run_tool, path, segment)

    assert reply.startswith("Error"), reply
    assert etree.tostring(state.context.workbooks[_check_path(str(path))]) == before


def test_setting_twice_leaves_one_tooltip(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    assert not _set(run_tool, path, {"text": "first"}).startswith("Error")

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

    assert not reply.startswith("Error"), reply
    root = state.context.workbooks[_check_path(str(path))].getroot()
    runs = root.xpath("//worksheet[@name='Sheet 1']//customized-tooltip//run/text()")
    assert runs == [expected]
