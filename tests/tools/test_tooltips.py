"""tableau_set_tooltip: font checks and one tooltip per pane."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from lxml import etree
from schema_cases.schema_case import BASE_TWB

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
