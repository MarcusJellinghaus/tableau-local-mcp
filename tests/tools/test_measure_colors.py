"""tableau_set_color_palette on a chart of several measures: one colour per measure."""

from collections.abc import Callable
from pathlib import Path

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp.tools.color_palette import (
    SetColorPaletteInput,
    tableau_set_color_palette,
)
from tableau_local_mcp.tools.worksheets_create import (
    CreateWorksheetInput,
    tableau_create_worksheet,
)
from tableau_local_mcp.tools.worksheets_modify import (
    ModifyWorksheetInput,
    tableau_modify_worksheet,
)
from tableau_local_mcp.workbook_io import _parse_workbook

RunTool = Callable[..., str]

_DS = "[federated.sales]."
_AMOUNT = f'"{_DS}[sum:Amount:qk]"'
_RATIO = f'"{_DS}[usr:Calculation_1:qk]"'
_ENTRY = (
    "datasources/datasource[@name='federated.sales']/style"
    "/style-rule[@element='mark']/encoding[@field='[:Measure Names]']"
)


def _chart(
    run_tool: RunTool,
    path: Path,
    measures: list[str] | None = None,
    name: str = "Chart",
) -> None:
    run_tool(
        tableau_create_worksheet,
        CreateWorksheetInput,
        filepath=str(path),
        worksheet_name=name,
        mark_type="Bar",
        cols=["Region"],
        measure_filter=measures or ["Amount", "Profit Ratio"],
    )


def _colors(run_tool: RunTool, path: Path, **args: object) -> str:
    call: dict[str, object] = {"worksheet_name": "Chart", **args}
    return run_tool(
        tableau_set_color_palette, SetColorPaletteInput, filepath=str(path), **call
    )


def _root(path: Path) -> etree._Element:
    return _parse_workbook(str(path)).getroot()


def _maps(path: Path) -> list[tuple[str | None, str | None]]:
    return [
        (m.findtext("bucket"), m.get("to"))
        for m in _root(path).findall(f"{_ENTRY}/map")
    ]


def _mark_color(path: Path, sheet: str = "Chart") -> str | None:
    fmt = _root(path).find(
        f"worksheets/worksheet[@name='{sheet}']/table/style"
        "/style-rule[@element='mark']/format[@attr='mark-color']"
    )
    return None if fmt is None else fmt.get("value")


@pytest.fixture(name="path")
def _path(write_twb: Callable[[str], Path], run_tool: RunTool) -> Path:
    path = write_twb(BASE_TWB)
    _chart(run_tool, path)
    return path


def test_two_colors_land_on_the_measures_in_filter_order(
    path: Path, run_tool: RunTool
) -> None:
    reply = _colors(run_tool, path, custom_colors=["#111111", "#222222"])

    assert reply == (
        "Set colors on 'Chart': SUM(Amount) #111111, Profit Ratio #222222."
    )
    assert _maps(path) == [(_AMOUNT, "#111111"), (_RATIO, "#222222")]
    entry = _root(path).find(_ENTRY)
    assert entry is not None
    assert (entry.get("type"), entry.get("reverse"), entry.get("palette")) == (
        "palette",
        None,
        None,
    )
    assert _mark_color(path) is None


def test_colors_follow_the_order_after_modify(path: Path, run_tool: RunTool) -> None:
    run_tool(
        tableau_modify_worksheet,
        ModifyWorksheetInput,
        filepath=str(path),
        worksheet_name="Chart",
        measure_filter=["Profit Ratio", "Amount"],
    )

    _colors(run_tool, path, custom_colors=["#111111", "#222222"])

    assert _maps(path) == [(_RATIO, "#111111"), (_AMOUNT, "#222222")]


def test_reverse_turns_the_list_round(path: Path, run_tool: RunTool) -> None:
    reply = _colors(run_tool, path, custom_colors=["#111111", "#222222"], reverse=True)

    assert reply == (
        "Set colors on 'Chart': SUM(Amount) #222222, Profit Ratio #111111."
    )
    assert _maps(path) == [(_AMOUNT, "#222222"), (_RATIO, "#111111")]
    entry = _root(path).find(_ENTRY)
    assert entry is not None
    assert entry.get("reverse") is None


def test_one_color_on_a_one_measure_chart_is_a_map(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _chart(run_tool, path, ["Amount"])

    reply = _colors(run_tool, path, custom_colors=["#111111"])

    assert reply == "Set colors on 'Chart': SUM(Amount) #111111."
    assert _maps(path) == [(_AMOUNT, "#111111")]
    assert _mark_color(path) is None


def test_mark_color_sets_the_mark_color(path: Path, run_tool: RunTool) -> None:
    _colors(run_tool, path, custom_colors=["#111111", "#222222"], mark_color="#333333")

    assert _mark_color(path) == "#333333"
    assert _maps(path) == [(_AMOUNT, "#111111"), (_RATIO, "#222222")]


@pytest.mark.parametrize("colors", [["#111111"], ["#111111", "#222222", "#333333"]])
def test_wrong_number_of_colors_names_the_measures(
    path: Path, run_tool: RunTool, colors: list[str]
) -> None:
    before = etree.tostring(_root(path))

    with pytest.raises(ToolFailure) as caught:
        _colors(run_tool, path, custom_colors=colors)

    assert str(caught.value) == (
        "'Chart' shows 2 measures; give one color each, in this order:"
        " SUM(Amount), Profit Ratio."
    )
    assert etree.tostring(_root(path)) == before


@pytest.mark.parametrize("colors", [["#111111"], ["#111111", "#222222"]])
def test_palette_name_with_custom_colors_is_refused(
    path: Path, run_tool: RunTool, colors: list[str]
) -> None:
    with pytest.raises(ToolFailure) as caught:
        _colors(run_tool, path, custom_colors=colors, palette_name="tableau10_0")

    assert str(caught.value) == "Give either palette_name or custom_colors, not both."


def test_nothing_goes_into_preferences(path: Path, run_tool: RunTool) -> None:
    _colors(run_tool, path, custom_colors=["#111111", "#222222"])

    assert not _root(path).findall("preferences/color-palette")


def test_also_changes_names_only_sheets_that_share_a_measure(
    path: Path, run_tool: RunTool
) -> None:
    _chart(run_tool, path, ["Profit Ratio"], name="Ratio")
    _chart(run_tool, path, ["Amount"], name="Amount")

    reply = _colors(run_tool, path, worksheet_name="Amount", custom_colors=["#111111"])

    assert reply == (
        "Set colors on 'Amount': SUM(Amount) #111111. Also changes: 'Chart'."
    )


def test_palette_name_replaces_the_whole_entry(path: Path, run_tool: RunTool) -> None:
    _colors(run_tool, path, custom_colors=["#111111", "#222222"])

    _colors(run_tool, path, palette_name="tableau10_0")

    entry = _root(path).find(_ENTRY)
    assert entry is not None
    assert entry.get("palette") == "tableau10_0"
    assert _maps(path) == []


def test_filter_of_all_measures_keeps_the_plain_palette(
    path: Path, run_tool: RunTool
) -> None:
    """A filter that doesn't list the measures doesn't tell which colour is whose."""
    root = _root(path)
    filt = root.find("worksheets/worksheet[@name='Chart']/table/view/filter")
    assert filt is not None
    for child in list(filt):
        filt.remove(child)
    etree.SubElement(filt, "groupfilter", function="level-members")

    reply = _colors(run_tool, path, custom_colors=["#111111", "#222222", "#333333"])

    assert reply == "Set colors on 'Chart', new palette 'Measure Names'."
    assert _maps(path) == []
