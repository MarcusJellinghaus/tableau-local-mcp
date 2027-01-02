"""MCP tool that sets a worksheet's mark color or color palette."""

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import Field

from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.dashboard_xml import _check_color
from tableau_local_mcp.field_reading import _instance_columns, _instance_label
from tableau_local_mcp.models_common import ToolInput, WorkbookPath
from tableau_local_mcp.palette_xml import (
    _color_field,
    _listed_measures,
    _measure_colors,
    _palette_encoding,
    _palette_name,
    _sheets_coloured_by,
    _sheets_showing,
    _workbook_palette,
)
from tableau_local_mcp.replies import _also, _reply
from tableau_local_mcp.sheet_lookup import _worksheet_named
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit, _store_workbook
from tableau_local_mcp.xml_helpers import _is_continuous, _ref_parts, _table_style_rule


class ModifyColorPaletteInput(ToolInput):
    """Input for setting a worksheet's mark color or color palette."""

    file_path: WorkbookPath
    worksheet_name: str = Field(..., description="Name of the worksheet")
    palette_name: str | None = Field(
        default=None,
        description="Built-in palette name (e.g., 'tableau10_0', 'blue_10_0', 'orange_10_0', 'green_10_0', 'seattle-grays-5_0', 'superfishel-stone-10_0')",
    )
    palette_type: str = Field(
        default="ordered-sequential",
        description=(
            "Palette type of custom_colors on a measure: 'regular', "
            "'ordered-sequential', 'ordered-diverging'"
        ),
    )
    custom_colors: list[str] | None = Field(
        default=None,
        description=(
            "List of #RRGGBB colors. On a sheet colored by Measure Names that lists "
            "its measures: one per measure, in their order. Otherwise, without "
            "mark_color, the first color also sets the mark color; two or more need "
            "a field on Color and can't come with palette_name."
        ),
    )
    mark_color: str | None = Field(
        default=None,
        description="Set the default mark color (#RRGGBB, e.g., '#4e79a7'). Works even without a field on Color.",
    )
    reverse: bool = Field(default=False, description="Reverse the color palette")


_PALETTE_TYPES = ("regular", "ordered-sequential", "ordered-diverging")


@mcp.tool(
    description=(
        "Set the default mark color, a built-in palette or custom hex colors of a "
        "worksheet. A palette of a text (not continuous) field applies to every sheet "
        "colored by that field."
    ),
    annotations=tool_labels(read_only=False, destructive=True, idempotent=True),
)
async def modify_color_palette(params: ModifyColorPaletteInput) -> str:
    """Set a worksheet's mark color or the palette of its colour field.

    A continuous field's palette goes into the sheet's mark style rule, custom colours
    as a nested custom palette. Any other field's palette goes into its datasource,
    custom colours as a workbook palette in <preferences> named after the field. On a
    sheet coloured by Measure Names whose filter lists the measures, custom colours
    are one per measure: a <map> each in the datasource's Measure Names entry.

    Returns:
        One line naming the worksheet, the name of a workbook palette the tool
        created or each measure with its colour, and the other sheets the change
        reaches.

    Raises:
        ToolFailure: If a colour, the palette type or the worksheet is not valid, a
            palette has no field on Color to go on, the colours don't match the
            measures, or nothing is to change; the message says why.
    """
    custom = params.custom_colors or []
    if params.mark_color:
        _check_color(params.mark_color)
    for color in custom:
        _check_color(color)
    if params.palette_type not in _PALETTE_TYPES:
        raise ToolFailure(
            f"Invalid palette type '{params.palette_type}'. "
            f"Use: {', '.join(_PALETTE_TYPES)}"
        )
    mark_color = params.mark_color or (custom[0] if custom else None)
    wants_palette = bool(params.palette_name) or len(custom) > 1
    if not mark_color and not wants_palette:
        raise ToolFailure(
            "No changes specified. Provide mark_color, palette_name, or custom_colors."
        )

    tree = _parse_workbook_for_edit(params.file_path)
    root = tree.getroot()
    ws = _worksheet_named(root, params.worksheet_name)
    params.worksheet_name = ws.get("name", "")

    table = ws.find("table")
    if table is None:
        raise ToolFailure("No table element in worksheet.")

    mn_field = _color_field(table) if custom else None
    instances = _instance_columns(root)

    def label(ref: str) -> str:
        return _instance_label(root, *_ref_parts(ref), instances)

    shown = _listed_measures(table, mn_field, label)
    if shown is not None:
        if params.palette_name:
            raise ToolFailure("Give either palette_name or custom_colors, not both.")
        if len(custom) != len(shown):
            count = f"{len(shown)} measure{'s' if len(shown) != 1 else ''}"
            raise ToolFailure(
                f"'{params.worksheet_name}' shows {count}; give one color each, in"
                f" this order: {', '.join(label(ref) for ref in shown)}."
            )
        mark_color = params.mark_color
        wants_palette = False
    elif params.palette_name and len(custom) > 1:
        raise ToolFailure(
            "Give either palette_name or several custom_colors, not both."
        )

    field = _color_field(table) if wants_palette else None
    if wants_palette and field is None:
        raise ToolFailure(
            f"Worksheet '{params.worksheet_name}' has no field on Color; "
            "add one with add_mark_property first."
        )

    if mark_color:
        rule = _table_style_rule(table, "mark")
        fmt = next(
            (f for f in rule.findall("format") if f.get("attr") == "mark-color"),
            None,
        )
        if fmt is None:
            fmt = etree.SubElement(rule, "format", attr="mark-color")
        fmt.set("value", mark_color)

    new_palette = ""
    others: list[str] = []
    if field is not None:
        continuous = _is_continuous(table, field)
        if not continuous and not params.palette_name:
            # Before _palette_encoding removes the field's own palette entry
            new_palette = _palette_name(root, field)
        enc = _palette_encoding(root, table, field)
        if params.palette_name:
            enc.set("palette", params.palette_name)
        elif continuous:
            enc.set("type", "custom-interpolated")
            palette = etree.SubElement(
                enc, "color-palette", name="Custom", type=params.palette_type
            )
            for color in custom:
                etree.SubElement(palette, "color").text = color
        else:
            _workbook_palette(root, new_palette, custom)
            enc.set("palette", new_palette)
        if params.reverse:
            enc.set("reverse", "true")
        if not continuous:
            others = [
                f"'{name}'"
                for name in _sheets_coloured_by(root, field)
                if name != params.worksheet_name
            ]

    head = f"Set colors on '{params.worksheet_name}'"
    if shown is not None and mn_field is not None:
        colors = custom[::-1] if params.reverse else custom
        pairs = list(zip(shown, colors, strict=True))
        _measure_colors(root, mn_field, pairs)
        others = [
            f"'{name}'"
            for name in _sheets_showing(root, mn_field, shown)
            if name != params.worksheet_name
        ]
        head += ": " + ", ".join(f"{label(ref)} {color}" for ref, color in pairs)

    _store_workbook(params.file_path, tree)

    if new_palette:
        head += f", new palette '{new_palette}'"
    return _reply(head + ".", _also("changes", others))
