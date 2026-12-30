"""tableau_set_color_palette: input checks, and where each kind of palette is stored."""

from collections.abc import Callable
from pathlib import Path

import pytest
from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from schema_cases.schema_case import BASE_TWB

from tableau_local_mcp import state
from tableau_local_mcp.tools.color_palette import (
    SetColorPaletteInput,
    tableau_set_color_palette,
)
from tableau_local_mcp.workbook_io import _check_path

RunTool = Callable[..., str]


def _root(path: Path) -> etree._Element:
    return state.context.workbooks[_check_path(str(path))].getroot()


def _sheet_2(path: Path) -> etree._Element:
    return next(w for w in _root(path).iter("worksheet") if w.get("name") == "Sheet 2")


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
    """The second call reuses the field's own palette name instead of numbering one."""
    path = write_twb(BASE_TWB)
    for colors in (["#FF0000", "#00FF00"], ["#0000FF", "#FFFF00", "#00FFFF"]):
        reply = run_tool(
            tableau_set_color_palette,
            SetColorPaletteInput,
            filepath=str(path),
            worksheet_name="Sheet 1",
            custom_colors=colors,
        )
        assert reply == "Set colors on 'Sheet 1', new palette 'Region'."

    root = _root(path)
    palettes = root.findall("preferences/color-palette")
    assert [p.get("name") for p in palettes] == ["Region"]
    assert [c.text for c in palettes[0]] == ["#0000FF", "#FFFF00", "#00FFFF"]
    assert len(root.findall(".//style-rule[@element='mark']/encoding")) == 1


# Sheet 2 coloured by Region too, without a palette entry of its own
_SHARED_REGION_TWB = BASE_TWB.replace(
    "<encodings />",
    "<encodings><color column='[federated.sales].[none:Region:nk]' /></encodings>",
)


def test_custom_dimension_colors_go_into_the_datasource(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    """A text field's palette is named after the field and shared by its sheets."""
    path = write_twb(_SHARED_REGION_TWB)
    reply = run_tool(
        tableau_set_color_palette,
        SetColorPaletteInput,
        filepath=str(path),
        worksheet_name="Sheet 1",
        custom_colors=["#FF0000", "#00FF00"],
    )

    assert reply == (
        "Set colors on 'Sheet 1', new palette 'Region'. Also changes: 'Sheet 2'."
    )
    root = _root(path)
    ds = root.find("datasources/datasource[@name='federated.sales']")
    assert ds is not None
    enc = ds.find("style/style-rule[@element='mark']/encoding")
    assert enc is not None
    assert [(key, enc.get(key)) for key in ("attr", "field", "type", "palette")] == [
        ("attr", "color"),
        ("field", "[none:Region:nk]"),
        ("type", "palette"),
        ("palette", "Region"),
    ]
    assert [ci.get("name") for ci in ds.findall("column-instance")] == [
        "[none:Region:nk]"
    ]
    assert not root.findall(".//worksheet//style-rule/encoding")


def test_custom_measure_names_colors_get_a_readable_palette_name(
    write_twb: Callable[[str], Path], run_tool: RunTool
) -> None:
    """Measure Names has no caption: the palette is named 'Measure Names', not its ref."""
    path = write_twb(
        BASE_TWB.replace(
            "<encodings />",
            "<encodings><color column='[federated.sales].[:Measure Names]' />"
            "</encodings>",
        )
    )
    reply = run_tool(
        tableau_set_color_palette,
        SetColorPaletteInput,
        filepath=str(path),
        worksheet_name="Sheet 2",
        custom_colors=["#FF0000", "#00FF00"],
    )

    assert reply == "Set colors on 'Sheet 2', new palette 'Measure Names'."
    root = _root(path)
    assert [p.get("name") for p in root.findall("preferences/color-palette")] == [
        "Measure Names"
    ]
    enc = root.find(
        "datasources/datasource[@name='federated.sales']"
        "/style/style-rule[@element='mark']/encoding"
    )
    assert enc is not None
    assert (enc.get("field"), enc.get("palette")) == (
        "[:Measure Names]",
        "Measure Names",
    )


@pytest.mark.parametrize(
    ("args", "palette"),
    [
        ({"palette_name": "blue_10_0", "reverse": True}, "blue_10_0"),
        ({"custom_colors": ["#FF0000", "#00FF00"], "reverse": True}, "Custom"),
    ],
    ids=["built_in", "custom"],
)
def test_measure_palette_stays_at_the_sheet(
    write_twb: Callable[[str], Path],
    run_tool: RunTool,
    args: dict[str, object],
    palette: str,
) -> None:
    path = write_twb(
        BASE_TWB.replace(
            "<encodings />",
            "<encodings><color column='[federated.sales].[sum:Amount:qk]' />"
            "</encodings>",
        )
    )
    reply = run_tool(
        tableau_set_color_palette,
        SetColorPaletteInput,
        filepath=str(path),
        worksheet_name="Sheet 2",
        **args,
    )

    assert reply == "Set colors on 'Sheet 2'."
    assert _root(path).find("datasources/datasource/style") is None
    enc = _sheet_2(path).find("table/style/style-rule[@element='mark']/encoding")
    assert enc is not None
    assert enc.get("field") == "[federated.sales].[sum:Amount:qk]"
    assert enc.get("reverse") == "true"
    nested = enc.find("color-palette")
    assert (
        enc.get("palette") or (nested.get("name") if nested is not None else None)
    ) == palette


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
    root = _root(path)
    assert root.find("preferences") is None
    assert root.find("datasources/datasource/style") is None
