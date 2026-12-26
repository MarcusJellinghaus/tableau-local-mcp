"""Encoding tools: field references and aggregations; the legend card needs an encoding."""

from collections.abc import Callable
from pathlib import Path

import pytest
from lxml import etree
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp import state
from tableau_local_mcp.tools.encodings import (
    AddEncodingInput,
    SetColorPaletteInput,
    SetLegendInput,
    tableau_add_encoding,
    tableau_set_color_palette,
    tableau_set_legend,
)
from tableau_local_mcp.workbook_io import _check_path

RunTool = Callable[..., str]


def _sheet_2(path: Path) -> etree._Element:
    root = state.context.workbooks[_check_path(str(path))].getroot()
    return next(w for w in root.iter("worksheet") if w.get("name") == "Sheet 2")


@pytest.mark.parametrize(
    ("field_name", "aggregation", "instance", "derivation"),
    [
        ("Profit Ratio", None, "[usr:Calculation_1:qk]", "User"),
        ("Order Date", None, "[none:Order Date:ok]", "None"),
        ("Amount", "countd", "[ctd:Amount:qk]", "CountD"),
        ("Amount", "median", "[med:Amount:qk]", "Median"),
    ],
    ids=["calculated_measure", "ordinal_dimension", "countd", "median"],
)
def test_add_encoding_writes_reference_and_instance(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    field_name: str,
    aggregation: str | None,
    instance: str,
    derivation: str,
) -> None:
    path = write_twb(BASE_TWB)
    reply = run_tool(
        tableau_add_encoding,
        AddEncodingInput,
        filepath=str(path),
        worksheet_name="Sheet 2",
        encoding_type="size",
        field_name=field_name,
        aggregation=aggregation,
    )
    assert not reply.startswith("Error"), reply

    sheet = _sheet_2(path)
    size = sheet.find("table/panes/pane/encodings/size")
    assert size is not None
    assert size.get("column") == f"[federated.sales].{instance}"
    instances = [
        ci for ci in sheet.iter("column-instance") if ci.get("name") == instance
    ]
    assert len(instances) == 1
    assert instances[0].get("derivation") == derivation


def test_unknown_aggregation_is_an_error(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    reply = run_tool(
        tableau_add_encoding,
        AddEncodingInput,
        filepath=str(path),
        worksheet_name="Sheet 2",
        encoding_type="size",
        field_name="Amount",
        aggregation="mode",
    )
    assert reply.startswith("Error: Unknown aggregation 'mode'"), reply
    assert _check_path(str(path)) not in state.context.workbooks


def _legend_cards(path: Path, legend_type: str) -> list[etree._Element]:
    root = state.context.workbooks[_check_path(str(path))].getroot()
    return [
        card
        for win in root.findall("./windows/window")
        if win.get("name") == "Sheet 1"
        for card in win.iter("card")
        if card.get("type") == legend_type
    ]


def test_legend_without_encoding_is_an_error(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    reply = run_tool(
        tableau_set_legend,
        SetLegendInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        legend_type="size",
    )
    assert reply.startswith("Error"), reply
    assert "no size encoding" in reply


def test_showing_twice_adds_one_card(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    for _ in range(2):
        reply = run_tool(
            tableau_set_legend,
            SetLegendInput,
            filepath=str(path),
            worksheet_name="Sheet 1",
            legend_type="color",
        )
        assert not reply.startswith("Error"), reply
    assert len(_legend_cards(path, "color")) == 1


def test_palette_without_color_encoding_is_an_error(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    reply = run_tool(
        tableau_set_color_palette,
        SetColorPaletteInput,
        filepath=str(path),
        worksheet_name="Sheet 2",
        palette_name="tableau10_0",
    )
    assert reply.startswith("Error: Worksheet 'Sheet 2' has no color encoding"), reply
    assert not _sheet_2(path).findall(".//style-rule")


@pytest.mark.parametrize(
    ("args", "message"),
    [
        ({"mark_color": "blue"}, "Error: Color 'blue'"),
        ({"custom_colors": ["#FF0000", "red"]}, "Error: Color 'red'"),
        ({"palette_type": "sequential"}, "Error: Invalid palette type"),
    ],
    ids=["mark_color", "custom_color", "palette_type"],
)
def test_invalid_color_input_is_an_error(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    args: dict[str, object],
    message: str,
) -> None:
    path = write_twb(BASE_TWB)
    reply = run_tool(
        tableau_set_color_palette,
        SetColorPaletteInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        **args,
    )
    assert reply.startswith(message), reply


def test_custom_dimension_colors_twice_leave_one_palette(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    for colors in (["#FF0000", "#00FF00"], ["#0000FF", "#FFFF00", "#00FFFF"]):
        reply = run_tool(
            tableau_set_color_palette,
            SetColorPaletteInput,
            filepath=str(path),
            worksheet_name="Sheet 1",
            custom_colors=colors,
        )
        assert not reply.startswith("Error"), reply

    root = state.context.workbooks[_check_path(str(path))].getroot()
    palettes = [
        p
        for p in root.findall("preferences/color-palette")
        if p.get("name") == "Sheet 1 Region"
    ]
    assert len(palettes) == 1
    assert [c.text for c in palettes[0]] == ["#0000FF", "#FFFF00", "#00FFFF"]
    assert len(root.findall(".//style-rule[@element='mark']/encoding")) == 1


def test_palette_name_with_several_custom_colors_is_an_error(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    reply = run_tool(
        tableau_set_color_palette,
        SetColorPaletteInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        palette_name="tableau10_0",
        custom_colors=["#FF0000", "#00FF00"],
    )
    assert reply.startswith("Error: Give either palette_name or several"), reply
    assert _check_path(str(path)) not in state.context.workbooks


# Sales with a text connection whose raw column Segment has no datasource <column>
_RAW_SEGMENT_TWB = BASE_TWB.replace(
    "<datasource caption='Sales' inline='true' name='federated.sales' version='26.3'>",
    "<datasource caption='Sales' inline='true' name='federated.sales' version='26.3'>"
    "<connection class='textscan' directory='.' filename='a.csv'>"
    "<relation name='a.csv' table='[a#csv]' type='table'><columns>"
    "<column datatype='string' name='Segment' ordinal='0'/>"
    "</columns></relation></connection>",
)


def test_raw_connection_column_gets_one_clean_dependency(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    schema_errors: Callable[[Path], list[str]],
) -> None:
    """A field only in the connection is placed, with one bracketed dependency column."""
    path = write_twb(_RAW_SEGMENT_TWB)
    for encoding_type in ("detail", "color"):
        reply = run_tool(
            tableau_add_encoding,
            AddEncodingInput,
            filepath=str(path),
            worksheet_name="Sheet 2",
            encoding_type=encoding_type,
            field_name="Segment",
        )
        assert not reply.startswith("Error"), reply

    sheet = _sheet_2(path)
    columns = sheet.findall(
        "table/view/datasource-dependencies/column[@name='[Segment]']"
    )
    assert len(columns) == 1
    assert (columns[0].get("role"), columns[0].get("ordinal")) == ("dimension", None)
    assert not sheet.findall(".//datasource-dependencies/column[@name='Segment']")
    assert sheet.find("table/panes/pane/encodings/lod") is not None
    assert schema_errors(path) == []
