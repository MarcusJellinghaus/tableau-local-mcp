"""Encoding tools: field references and aggregations; the legend card needs an encoding."""

from collections.abc import Callable
from pathlib import Path

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp import state
from tableau_local_mcp.tools.encodings import (
    AddEncodingInput,
    RemoveEncodingInput,
    SetColorPaletteInput,
    SetLegendInput,
    tableau_add_encoding,
    tableau_remove_encoding,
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
    assert reply == f"Added size {instance[1:-1]} on 'Sheet 2'."

    sheet = _sheet_2(path)
    size = sheet.find("table/panes/pane/encodings/size")
    assert size is not None
    assert size.get("column") == f"[federated.sales].{instance}"
    instances = [
        ci for ci in sheet.iter("column-instance") if ci.get("name") == instance
    ]
    assert len(instances) == 1
    assert instances[0].get("derivation") == derivation


def _mark_formats(path: Path) -> list[tuple[str | None, str | None]]:
    """Return the (attr, value) pairs of the "Sheet 2" pane's mark style rule."""
    pane = _sheet_2(path).find("table/panes/pane")
    assert pane is not None
    return [
        (f.get("attr"), f.get("value"))
        for f in pane.findall("style/style-rule[@element='mark']/format")
    ]


def _add_amount(path: Path, run_tool: RunTool, encoding_type: str) -> str:
    return run_tool(
        tableau_add_encoding,
        AddEncodingInput,
        filepath=str(path),
        worksheet_name="Sheet 2",
        encoding_type=encoding_type,
        field_name="Amount",
    )


@pytest.mark.parametrize("encoding_type", ["label", "text"])
def test_label_encoding_shows_mark_labels(
    write_twb: Callable[[str], Path], run_tool: RunTool, encoding_type: str
) -> None:
    """Tableau draws the label values only when the pane also shows mark labels."""
    path = write_twb(BASE_TWB)
    _add_amount(path, run_tool, encoding_type)

    pane = _sheet_2(path).find("table/panes/pane")
    assert pane is not None
    assert pane[-1].tag == "style"
    assert _mark_formats(path) == [("mark-labels-show", "true")]


def test_label_added_twice_shows_mark_labels_once(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    for _ in range(2):
        _add_amount(path, run_tool, "label")

    assert _mark_formats(path) == [("mark-labels-show", "true")]


@pytest.mark.parametrize(
    ("format_xml", "expected"),
    [
        (
            "<format attr='mark-color' value='#FF0000' />",
            [("mark-color", "#FF0000"), ("mark-labels-show", "true")],
        ),
        (
            "<format attr='mark-labels-show' value='false' />",
            [("mark-labels-show", "true")],
        ),
    ],
    ids=["mark_color", "labels_off"],
)
def test_label_joins_existing_pane_style(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    schema_errors: Callable[[Path], list[str]],
    format_xml: str,
    expected: list[tuple[str, str]],
) -> None:
    """The pane's own style rule gets the setting; its other formats stay."""
    assert BASE_TWB.count("<encodings />") == 1
    path = write_twb(
        BASE_TWB.replace(
            "<encodings />",
            f"<encodings /><style><style-rule element='mark'>{format_xml}"
            "</style-rule></style>",
        )
    )
    _add_amount(path, run_tool, "label")

    pane = _sheet_2(path).find("table/panes/pane")
    assert pane is not None
    assert len(pane.findall("style")) == 1
    assert _mark_formats(path) == expected
    assert schema_errors(path) == []


def _remove(path: Path, run_tool: RunTool, encoding_type: str) -> str:
    return run_tool(
        tableau_remove_encoding,
        RemoveEncodingInput,
        filepath=str(path),
        worksheet_name="Sheet 2",
        encoding_type=encoding_type,
    )


@pytest.mark.parametrize("encoding_type", ["label", "text"])
def test_removed_label_switches_mark_labels_off(
    write_twb: Callable[[str], Path], run_tool: RunTool, encoding_type: str
) -> None:
    """Without a label the pane keeps no mark-label setting and no empty style."""
    path = write_twb(BASE_TWB)
    _add_amount(path, run_tool, encoding_type)
    _remove(path, run_tool, encoding_type)

    pane = _sheet_2(path).find("table/panes/pane")
    assert pane is not None
    assert pane.find("encodings/text") is None
    assert pane.find("style") is None


def test_removed_label_keeps_other_pane_formats(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    schema_errors: Callable[[Path], list[str]],
) -> None:
    assert BASE_TWB.count("<encodings />") == 1
    path = write_twb(
        BASE_TWB.replace(
            "<encodings />",
            "<encodings /><style><style-rule element='mark'>"
            "<format attr='mark-color' value='#FF0000' /></style-rule></style>",
        )
    )
    _add_amount(path, run_tool, "label")
    _remove(path, run_tool, "label")

    assert _mark_formats(path) == [("mark-color", "#FF0000")]
    assert schema_errors(path) == []


def test_unknown_aggregation_is_an_error(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    with pytest.raises(ToolFailure, match="^Unknown aggregation 'mode'"):
        run_tool(
            tableau_add_encoding,
            AddEncodingInput,
            filepath=str(path),
            worksheet_name="Sheet 2",
            encoding_type="size",
            field_name="Amount",
            aggregation="mode",
        )
    assert _check_path(str(path)) not in state.context.workbooks


def test_field_already_on_a_repeatable_shelf_is_a_normal_reply(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    """Placing a field a second time on Detail changes nothing and is not a failure."""
    path = write_twb(BASE_TWB)
    replies = [
        run_tool(
            tableau_add_encoding,
            AddEncodingInput,
            filepath=str(path),
            worksheet_name="Sheet 2",
            encoding_type="detail",
            field_name="Region",
        )
        for _ in range(2)
    ]

    assert replies[1] == (
        "No change: 'Region' is already on the detail shelf of 'Sheet 2'."
    )
    assert len(_sheet_2(path).findall("table/panes/pane/encodings/lod")) == 1


@pytest.mark.parametrize(
    ("args", "message"),
    [
        ({"worksheet_name": "Nope"}, r"^Worksheet 'Nope' not found\.$"),
        ({"encoding_type": "glow"}, "^Invalid encoding type 'glow'"),
        ({"field_name": "Nope"}, "^Field 'Nope' not found.\nAvailable: "),
    ],
    ids=["worksheet", "encoding_type", "field"],
)
def test_add_encoding_unknown_input_is_an_error(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    args: dict[str, str],
    message: str,
) -> None:
    path = write_twb(BASE_TWB)
    call = {
        "worksheet_name": "Sheet 2",
        "encoding_type": "size",
        "field_name": "Amount",
        **args,
    }
    with pytest.raises(ToolFailure, match=message):
        run_tool(tableau_add_encoding, AddEncodingInput, filepath=str(path), **call)


def test_angle_writes_one_wedge_size(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    """Tableau draws a pie's slices from <wedge-size> in the pane's encodings."""
    path = write_twb(BASE_TWB)
    reply = _add_amount(path, run_tool, "angle")

    assert reply == "Added angle sum:Amount:qk on 'Sheet 2'."
    encodings = _sheet_2(path).find("table/panes/pane/encodings")
    assert encodings is not None
    assert [(e.tag, e.get("column")) for e in encodings] == [
        ("wedge-size", "[federated.sales].[sum:Amount:qk]")
    ]


@pytest.mark.parametrize("field_name", ["Region", "tdy:Order Date:qk"])
def test_angle_with_a_dimension_is_refused(
    write_twb: Callable[[str], Path], run_tool: RunTool, field_name: str
) -> None:
    """A dimension, also a continuous date, can't be an angle; nothing changes."""
    path = write_twb(BASE_TWB)
    before = path.read_bytes()
    with pytest.raises(
        ToolFailure,
        match=rf"^Angle needs an aggregated measure; '{field_name}' is a dimension\.$",
    ):
        run_tool(
            tableau_add_encoding,
            AddEncodingInput,
            filepath=str(path),
            worksheet_name="Sheet 2",
            encoding_type="angle",
            field_name=field_name,
        )

    assert path.read_bytes() == before
    assert not list(_sheet_2(path).iter("wedge-size"))


def test_remove_angle_removes_wedge_size(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    _add_amount(path, run_tool, "angle")
    reply = _remove(path, run_tool, "angle")

    assert reply == "Removed angle from 'Sheet 2'."
    assert not list(_sheet_2(path).iter("wedge-size"))


def test_remove_missing_encoding_is_an_error(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    with pytest.raises(
        ToolFailure,
        match=r"^No 'shape' encoding found on worksheet 'Sheet 2'\.$",
    ):
        run_tool(
            tableau_remove_encoding,
            RemoveEncodingInput,
            filepath=str(path),
            worksheet_name="Sheet 2",
            encoding_type="shape",
        )


def test_remove_encoding_from_unknown_worksheet_is_an_error(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    with pytest.raises(ToolFailure, match=r"^Worksheet 'Nope' not found\.$"):
        run_tool(
            tableau_remove_encoding,
            RemoveEncodingInput,
            filepath=str(path),
            worksheet_name="Nope",
            encoding_type="color",
        )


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
    with pytest.raises(
        ToolFailure, match=r"^Worksheet 'Sheet 1' has no size encoding\.$"
    ):
        run_tool(
            tableau_set_legend,
            SetLegendInput,
            filepath=str(path),
            worksheet_name="Sheet 1",
            legend_type="size",
        )


def test_showing_twice_adds_one_card(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    """Showing a shown legend is a normal reply that adds no second card."""
    path = write_twb(BASE_TWB)
    replies = [
        run_tool(
            tableau_set_legend,
            SetLegendInput,
            filepath=str(path),
            worksheet_name="Sheet 1",
            legend_type="color",
        )
        for _ in range(2)
    ]

    assert replies[1] == "No change: the color legend on 'Sheet 1' is already shown."
    assert len(_legend_cards(path, "color")) == 1


def test_hiding_a_hidden_legend_is_a_normal_reply(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    reply = run_tool(
        tableau_set_legend,
        SetLegendInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        legend_type="color",
        visible=False,
    )

    assert reply == "No change: the color legend on 'Sheet 1' is already hidden."


def test_palette_without_color_encoding_is_an_error(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    with pytest.raises(ToolFailure, match="^Worksheet 'Sheet 2' has no color encoding"):
        run_tool(
            tableau_set_color_palette,
            SetColorPaletteInput,
            filepath=str(path),
            worksheet_name="Sheet 2",
            palette_name="tableau10_0",
        )
    assert not _sheet_2(path).findall(".//style-rule")


def test_no_colour_change_is_an_error(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    with pytest.raises(
        ToolFailure,
        match=(
            r"^No changes specified\. Provide mark_color, palette_name, or "
            r"custom_colors\.$"
        ),
    ):
        run_tool(
            tableau_set_color_palette,
            SetColorPaletteInput,
            filepath=str(path),
            worksheet_name="Sheet 1",
            reverse=True,
        )
    assert _check_path(str(path)) not in state.context.workbooks


@pytest.mark.parametrize(
    ("args", "message"),
    [
        ({"mark_color": "blue"}, "^Color 'blue'"),
        ({"custom_colors": ["#FF0000", "red"]}, "^Color 'red'"),
        ({"palette_type": "sequential"}, "^Invalid palette type"),
        ({"mark_color": "#FF0000", "worksheet_name": "Nope"}, "^Worksheet 'Nope'"),
    ],
    ids=["mark_color", "custom_color", "palette_type", "worksheet"],
)
def test_invalid_color_input_is_an_error(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    args: dict[str, object],
    message: str,
) -> None:
    path = write_twb(BASE_TWB)
    call: dict[str, object] = {"worksheet_name": "Sheet 1", **args}
    with pytest.raises(ToolFailure, match=message):
        run_tool(
            tableau_set_color_palette,
            SetColorPaletteInput,
            filepath=str(path),
            **call,
        )


def test_custom_dimension_colors_twice_leave_one_palette(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    path = write_twb(BASE_TWB)
    for colors in (["#FF0000", "#00FF00"], ["#0000FF", "#FFFF00", "#00FFFF"]):
        run_tool(
            tableau_set_color_palette,
            SetColorPaletteInput,
            filepath=str(path),
            worksheet_name="Sheet 1",
            custom_colors=colors,
        )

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
    with pytest.raises(ToolFailure, match="^Give either palette_name or several"):
        run_tool(
            tableau_set_color_palette,
            SetColorPaletteInput,
            filepath=str(path),
            worksheet_name="Sheet 1",
            palette_name="tableau10_0",
            custom_colors=["#FF0000", "#00FF00"],
        )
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
        run_tool(
            tableau_add_encoding,
            AddEncodingInput,
            filepath=str(path),
            worksheet_name="Sheet 2",
            encoding_type=encoding_type,
            field_name="Segment",
        )

    sheet = _sheet_2(path)
    columns = sheet.findall(
        "table/view/datasource-dependencies/column[@name='[Segment]']"
    )
    assert len(columns) == 1
    assert (columns[0].get("role"), columns[0].get("ordinal")) == ("dimension", None)
    assert not sheet.findall(".//datasource-dependencies/column[@name='Segment']")
    assert sheet.find("table/panes/pane/encodings/lod") is not None
    assert schema_errors(path) == []
