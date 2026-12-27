"""MCP tools that add and remove worksheet encodings and set color palettes and legends."""

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel, Field

from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.dashboard_xml import _check_color
from tableau_local_mcp.field_lookup import _add_dependencies, _field_info
from tableau_local_mcp.field_refs import _resolve_sheet_field
from tableau_local_mcp.formula_text import _short_ref
from tableau_local_mcp.models_common import WorkbookPath
from tableau_local_mcp.replies import _reply
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit, _store_workbook
from tableau_local_mcp.worksheet_xml import (
    _PANE_ORDER,
    _add_right_card,
    _color_field,
    _datasource_note,
    _find_cards,
    _first_pane,
    _palette_encoding,
    _remove_cards,
    _set_mark_labels,
    _worksheet_window,
)
from tableau_local_mcp.xml_helpers import (
    _find_ws_datasource,
    _is_aggregated_ref,
    _table_style_rule,
)
from tableau_local_mcp.xml_order import _WORKBOOK_ORDER, _insert_in_order

# Encoding type -> its element in a pane's <encodings>
_ENCODING_TAGS = {
    "color": "color",
    "size": "size",
    "label": "text",
    "text": "text",
    "detail": "lod",
    "tooltip": "tooltip",
    "shape": "shape",
    "angle": "wedge-size",
}
# Shelves that hold several fields; the others hold one
_REPEATABLE = {"lod", "tooltip"}
# Aggregation -> prefix of the field reference
_AGG_PREFIX = {
    "sum": "sum",
    "avg": "avg",
    "min": "min",
    "max": "max",
    "count": "cnt",
    "countd": "ctd",
    "median": "med",
    "none": "none",
}


def _find_worksheet(root: etree._Element, name: str) -> etree._Element:
    """Find a worksheet by its exact name.

    Returns:
        The ``<worksheet>`` element.

    Raises:
        ToolFailure: If no worksheet has that name; the message says why.
    """
    for w in root.findall(".//worksheet"):
        if w.get("name") == name:
            return w
    raise ToolFailure(f"Worksheet '{name}' not found.")


class AddEncodingInput(BaseModel):
    """Input for placing a field on an encoding shelf of a worksheet."""

    filepath: WorkbookPath
    worksheet_name: str = Field(..., description="Name of the worksheet")
    encoding_type: str = Field(
        ...,
        description="color, size, angle (a pie's slices), label, detail, tooltip, shape or text",
    )
    field_name: str = Field(
        ...,
        description="Field to place on the encoding shelf (e.g., 'Profit', 'Category')",
    )
    aggregation: str | None = Field(
        default=None,
        description="Aggregation: 'sum', 'avg', 'min', 'max', 'count', 'countd', 'median', 'none'. Auto-detected if omitted.",
    )
    datasource_name: str | None = Field(
        default=None, description="Datasource name (auto-detects from worksheet)"
    )


@mcp.tool(
    name="tableau_add_encoding",
    description=(
        "Put a field on a marks-card shelf of a worksheet: Color, Size, Angle (a pie's "
        "slices; needs a measure), Label, Detail, Tooltip, Shape. Detail and Tooltip hold "
        "several fields; the others one, which a new field replaces."
    ),
    annotations=tool_labels(read_only=False, destructive=False, idempotent=True),
)
async def tableau_add_encoding(params: AddEncodingInput) -> str:
    """Place a field on an encoding shelf of a worksheet.

    Returns:
        One line: added or replaced, the encoding and the resolved field in short form
        (``sum:Amount:qk``), plus the datasource the tool picked among several; or a
        "No change" line when the field already is on the shelf.

    Raises:
        ToolFailure: If the encoding type, aggregation, worksheet or field is not
            valid, or the angle field is not aggregated; the message says why.
    """
    enc_type = params.encoding_type.lower()
    tag = _ENCODING_TAGS.get(enc_type)
    if tag is None:
        raise ToolFailure(
            f"Invalid encoding type '{params.encoding_type}'. "
            f"Use: {', '.join(_ENCODING_TAGS)}"
        )
    agg = params.aggregation.lower() if params.aggregation else None
    if agg is not None and agg not in _AGG_PREFIX:
        raise ToolFailure(
            f"Unknown aggregation '{params.aggregation}'. Use: {', '.join(_AGG_PREFIX)}"
        )

    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()
    ws = _find_worksheet(root, params.worksheet_name)

    table = ws.find("table")
    view = table.find("view") if table is not None else None
    if table is None or view is None:
        raise ToolFailure("No table element in worksheet.")

    ds, ds_name = _find_ws_datasource(root, ws, params.datasource_name)

    info = _resolve_sheet_field(root, params.field_name, ds, ds_param=True)
    if info is None:
        avail = [
            col.get("caption", "") or col.get("name", "").strip("[]")
            for col in ds.findall("column")
            if col.get("role")
        ]
        raise ToolFailure(
            f"Field '{params.field_name}' not found.\n"
            f"Available: {', '.join(avail[:20])}"
        )
    if agg is not None and info["column_elem"].get("role") == "measure":
        info = _field_info(info["column_elem"], ds_name, (_AGG_PREFIX[agg],), "qk")
    ref = info["qualified_ref"]
    if tag == "wedge-size" and not _is_aggregated_ref(ref):
        raise ToolFailure(
            f"Angle needs an aggregated measure; '{params.field_name}' is a dimension."
        )

    pane = _first_pane(table)
    encodings = pane.find("encodings")
    if encodings is None:
        encodings = _insert_in_order(pane, "encodings", _PANE_ORDER)

    same = encodings.findall(tag)
    replaced = False
    if tag in _REPEATABLE:
        if any(e.get("column") == ref for e in same):
            return _reply(
                f"No change: '{params.field_name}' is already on the {enc_type} "
                f"shelf of '{params.worksheet_name}'."
            )
    else:
        for existing in same:
            encodings.remove(existing)
            replaced = True

    etree.SubElement(encodings, tag, column=ref)
    if tag == "text":
        # Tableau draws the label values only when the pane shows mark labels
        _set_mark_labels(pane, True)
    notes = _add_dependencies(view, ds, [info])

    _store_workbook(params.filepath, tree)

    verb = "Replaced" if replaced else "Added"
    return _reply(
        f"{verb} {enc_type} {_short_ref(ref)} on '{params.worksheet_name}'.",
        *notes,
        _datasource_note(root, params.datasource_name, ds),
    )


class RemoveEncodingInput(BaseModel):
    """Input for clearing an encoding shelf of a worksheet."""

    filepath: WorkbookPath
    worksheet_name: str = Field(..., description="Name of the worksheet")
    encoding_type: str = Field(
        ...,
        description="color, size, angle (a pie's slices), label, detail, tooltip, shape or text",
    )


@mcp.tool(
    name="tableau_remove_encoding",
    description="Clear a marks-card shelf of a worksheet (Color, Size, Angle, Label, Detail, Tooltip, Shape).",
    annotations=tool_labels(read_only=False, destructive=True, idempotent=True),
)
async def tableau_remove_encoding(params: RemoveEncodingInput) -> str:
    """Clear an encoding shelf of a worksheet.

    Returns:
        One line naming the cleared encoding and the worksheet.

    Raises:
        ToolFailure: If the encoding type or worksheet is not valid, or the shelf
            is empty; the message says why.
    """
    enc_type = params.encoding_type.lower()
    tag = _ENCODING_TAGS.get(enc_type)
    if tag is None:
        raise ToolFailure(
            f"Invalid encoding type '{params.encoding_type}'. "
            f"Use: {', '.join(_ENCODING_TAGS)}"
        )

    tree = _parse_workbook_for_edit(params.filepath)
    ws = _find_worksheet(tree.getroot(), params.worksheet_name)

    removed = False
    for encodings in ws.findall(".//pane/encodings"):
        hit = False
        # <encoding attr=…> is the form earlier versions of this tool wrote
        for enc in list(encodings):
            if enc.tag == tag or (
                enc.tag == "encoding" and _ENCODING_TAGS.get(enc.get("attr", "")) == tag
            ):
                encodings.remove(enc)
                hit = removed = True
        pane = encodings.getparent()
        if hit and tag == "text" and pane is not None:
            # A pane without a label must not keep showing mark labels
            _set_mark_labels(pane, False)

    if not removed:
        raise ToolFailure(
            f"No '{params.encoding_type}' encoding found on worksheet "
            f"'{params.worksheet_name}'."
        )

    _store_workbook(params.filepath, tree)
    return _reply(f"Removed {enc_type} from '{params.worksheet_name}'.")


class SetColorPaletteInput(BaseModel):
    """Input for setting a worksheet's mark color or color palette."""

    filepath: WorkbookPath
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
            "List of #RRGGBB colors (e.g., ['#1f77b4', '#ff7f0e']). Without mark_color, "
            "the first color also sets the default mark color; two or more need a field "
            "on Color and can't come with palette_name."
        ),
    )
    mark_color: str | None = Field(
        default=None,
        description="Set the default mark color (#RRGGBB, e.g., '#4e79a7'). Works even without a color encoding field.",
    )
    reverse: bool = Field(default=False, description="Reverse the color palette")


_PALETTE_TYPES = ("regular", "ordered-sequential", "ordered-diverging")


def _workbook_palette(root: etree._Element, name: str, colors: list[str]) -> None:
    """Write <color-palette name=… type='regular'> into <preferences>, once per name."""
    prefs = root.find("preferences")
    if prefs is None:
        prefs = _insert_in_order(root, "preferences", _WORKBOOK_ORDER)
    for old in prefs.findall("color-palette"):
        if old.get("name") == name:
            prefs.remove(old)
    palette = etree.SubElement(prefs, "color-palette", name=name, type="regular")
    for color in colors:
        etree.SubElement(palette, "color").text = color


def _field_caption(table: etree._Element, ref: str) -> str:
    """Return the caption of the column behind a qualified ref such as [ds].[none:Region:nk].

    Returns:
        The column's caption, else its name without brackets, else the ref's field part.
    """
    instance = "[" + ref.rsplit("].[", 1)[-1].lstrip("[")
    for deps in table.findall("view/datasource-dependencies"):
        ci = next(
            (c for c in deps.findall("column-instance") if c.get("name") == instance),
            None,
        )
        if ci is None:
            continue
        column = next(
            (c for c in deps.findall("column") if c.get("name") == ci.get("column")),
            None,
        )
        if column is not None:
            return column.get("caption") or column.get("name", "").strip("[]")
    parts = instance.strip("[]").split(":")
    return parts[1] if len(parts) == 3 else instance.strip("[]")


@mcp.tool(
    name="tableau_set_color_palette",
    description=(
        "Set colors on a worksheet. Can set the default mark color, "
        "a built-in palette, or custom hex colors on the color encoding."
    ),
    annotations=tool_labels(read_only=False, destructive=True, idempotent=True),
)
async def tableau_set_color_palette(params: SetColorPaletteInput) -> str:
    """Set a worksheet's mark color or color palette in the sheet's mark style rule.

    Custom colours of a dimension become a workbook palette in <preferences>, named
    '<sheet> <field caption>'; those of a measure a nested custom palette.

    Returns:
        One line naming the worksheet, and the name of a workbook palette the tool
        created.

    Raises:
        ToolFailure: If a colour, the palette type or the worksheet is not valid, a
            palette has no color encoding to go on, or nothing is to change; the
            message says why.
    """
    custom = params.custom_colors or []
    if params.mark_color:
        _check_color(params.mark_color)
    for color in custom:
        _check_color(color)
    if params.palette_name and len(custom) > 1:
        raise ToolFailure(
            "Give either palette_name or several custom_colors, not both."
        )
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

    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()
    ws = _find_worksheet(root, params.worksheet_name)

    table = ws.find("table")
    if table is None:
        raise ToolFailure("No table element in worksheet.")

    field = _color_field(table) if wants_palette else None
    if wants_palette and field is None:
        raise ToolFailure(
            f"Worksheet '{params.worksheet_name}' has no color encoding; "
            "add a field to Color first."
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
    if field is not None:
        enc = _palette_encoding(table, field)
        if params.palette_name:
            enc.set("palette", params.palette_name)
        elif field.endswith(":qk]"):
            enc.set("type", "custom-interpolated")
            palette = etree.SubElement(
                enc, "color-palette", name="Custom", type=params.palette_type
            )
            for color in custom:
                etree.SubElement(palette, "color").text = color
        else:
            new_palette = f"{params.worksheet_name} {_field_caption(table, field)}"
            _workbook_palette(root, new_palette, custom)
            enc.set("palette", new_palette)
        if params.reverse:
            enc.set("reverse", "true")

    _store_workbook(params.filepath, tree)

    if new_palette:
        return _reply(
            f"Set colors on '{params.worksheet_name}', new palette '{new_palette}'."
        )
    return _reply(f"Set colors on '{params.worksheet_name}'.")


class SetLegendInput(BaseModel):
    """Input for showing or hiding a worksheet legend."""

    filepath: WorkbookPath
    worksheet_name: str = Field(..., description="Name of the worksheet")
    legend_type: str = Field(
        default="color", description="Legend type: 'color', 'size', 'shape'"
    )
    visible: bool = Field(default=True, description="True to show, False to hide")


_LEGEND_TYPES = ("color", "size", "shape")


def _encoding_column(ws: etree._Element, encoding: str) -> str | None:
    """Return the field of the sheet's first ``<encodings>/<{encoding}>``, if any.

    Returns:
        The encoding's ``column`` reference, or None when no pane has that encoding.
    """
    for enc in ws.findall(f".//pane/encodings/{encoding}"):
        column = enc.get("column")
        if column:
            return column
    return None


@mcp.tool(
    name="tableau_set_legend",
    description=(
        "Show or hide the legend card of a worksheet's color, size or shape encoding."
    ),
    annotations=tool_labels(read_only=False, destructive=False, idempotent=True),
)
async def tableau_set_legend(params: SetLegendInput) -> str:
    """Show or hide the legend card of an encoding in the worksheet's window.

    Returns:
        One line naming the worksheet, or a "No change" line when the legend already is
        as asked.

    Raises:
        ToolFailure: If the legend type or worksheet is not valid, or the sheet has
            no such encoding; the message says why.
    """
    legend_type = params.legend_type.lower()
    if legend_type not in _LEGEND_TYPES:
        raise ToolFailure(
            f"Invalid legend type '{params.legend_type}'. "
            f"Use: {', '.join(_LEGEND_TYPES)}"
        )

    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()
    ws = _find_worksheet(root, params.worksheet_name)

    column = _encoding_column(ws, legend_type)
    if column is None:
        raise ToolFailure(
            f"Worksheet '{params.worksheet_name}' has no {legend_type} encoding."
        )

    win = _worksheet_window(root, params.worksheet_name)
    cards = win.find("cards")
    if cards is None:
        cards = etree.Element("cards")
        win.insert(0, cards)
    matches = _find_cards(cards, legend_type, column)

    if params.visible:
        if matches:
            return _reply(
                f"No change: the {legend_type} legend on '{params.worksheet_name}' "
                "is already shown."
            )
        _add_right_card(cards, legend_type, column, pane_spec_id="0")
    else:
        if not matches:
            return _reply(
                f"No change: the {legend_type} legend on '{params.worksheet_name}' "
                "is already hidden."
            )
        _remove_cards(matches)

    _store_workbook(params.filepath, tree)
    return _reply(f"Set legend on '{params.worksheet_name}'.")
