"""MCP tools that add and remove worksheet encodings and set color palettes and legends."""

from lxml import etree
from pydantic import BaseModel, Field

from tableau_local_mcp.app import mcp
from tableau_local_mcp.dashboard_xml import _check_color
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit, _store_workbook
from tableau_local_mcp.worksheet_xml import (
    _PANE_ORDER,
    _add_dependencies,
    _color_field,
    _first_pane,
    _palette_encoding,
    _worksheet_window,
)
from tableau_local_mcp.xml_helpers import (
    _WORKBOOK_ORDER,
    _find_ws_datasource,
    _insert_in_order,
    _resolve_field_full,
    _table_style_rule,
)

# Encoding type -> its element in a pane's <encodings>
_ENCODING_TAGS = {
    "color": "color",
    "size": "size",
    "label": "text",
    "text": "text",
    "detail": "lod",
    "tooltip": "tooltip",
    "shape": "shape",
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


class AddEncodingInput(BaseModel):
    """Input for placing a field on an encoding shelf of a worksheet."""

    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    worksheet_name: str = Field(..., description="Name of the worksheet")
    encoding_type: str = Field(
        ...,
        description="Encoding type: 'color', 'size', 'label', 'detail', 'tooltip', 'shape', 'text'",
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
        "Add a field to a worksheet encoding shelf (Color, Size, Label, Detail, Tooltip, Shape). "
        "This places a field on the marks card for visual encoding. Color, Size, Label and "
        "Shape hold one field, which a new one replaces; Detail and Tooltip hold several."
    ),
)
async def tableau_add_encoding(params: AddEncodingInput) -> str:
    """Place a field on an encoding shelf of a worksheet.

    Returns:
        Markdown confirmation, or a one-line error message.
    """
    try:
        enc_type = params.encoding_type.lower()
        tag = _ENCODING_TAGS.get(enc_type)
        if tag is None:
            return (
                f"Error: Invalid encoding type '{params.encoding_type}'. "
                f"Use: {', '.join(_ENCODING_TAGS)}"
            )
        agg = params.aggregation.lower() if params.aggregation else None
        if agg is not None and agg not in _AGG_PREFIX:
            return (
                f"Error: Unknown aggregation '{params.aggregation}'. "
                f"Use: {', '.join(_AGG_PREFIX)}"
            )

        tree = _parse_workbook_for_edit(params.filepath)
        root = tree.getroot()

        ws = None
        for w in root.findall(".//worksheet"):
            if w.get("name") == params.worksheet_name:
                ws = w
                break
        if ws is None:
            return f"Error: Worksheet '{params.worksheet_name}' not found."

        table = ws.find("table")
        view = table.find("view") if table is not None else None
        if table is None or view is None:
            return "Error: No table element in worksheet."

        ds, ds_name = _find_ws_datasource(root, ws, params.datasource_name)

        info = _resolve_field_full(params.field_name, ds, ds_name)
        if info is None:
            avail = [
                col.get("caption", "") or col.get("name", "").strip("[]")
                for col in ds.findall("column")
                if col.get("role")
            ]
            return f"Error: Field '{params.field_name}' not found.\nAvailable: {', '.join(avail[:20])}"
        if agg is not None and info["column_elem"].get("role") == "measure":
            info = _resolve_field_full(
                f"{_AGG_PREFIX[agg]}:{info['internal_name']}:qk", ds, ds_name
            )
            if info is None:
                return f"Error: Field '{params.field_name}' not found."
        ref = info["qualified_ref"]

        pane = _first_pane(table)
        encodings = pane.find("encodings")
        if encodings is None:
            encodings = _insert_in_order(pane, "encodings", _PANE_ORDER)

        same = encodings.findall(tag)
        if tag in _REPEATABLE:
            if any(e.get("column") == ref for e in same):
                return (
                    f"'{params.field_name}' is already on the {enc_type} shelf of "
                    f"'{params.worksheet_name}'."
                )
        else:
            for existing in same:
                encodings.remove(existing)

        etree.SubElement(encodings, tag, column=ref)
        _add_dependencies(view, ds, [info])

        _store_workbook(params.filepath, tree)

        return (
            f"✅ Added **{enc_type}** encoding to worksheet **{params.worksheet_name}**\n\n"
            f"**Field:** {params.field_name}\n"
            f"**Reference:** `{ref}`\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist this change."
        )
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"


class RemoveEncodingInput(BaseModel):
    """Input for clearing an encoding shelf of a worksheet."""

    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    worksheet_name: str = Field(..., description="Name of the worksheet")
    encoding_type: str = Field(
        ...,
        description="Encoding to remove: 'color', 'size', 'label', 'detail', 'tooltip', 'shape', 'text'",
    )


@mcp.tool(
    name="tableau_remove_encoding",
    description="Remove a field from a worksheet encoding shelf (Color, Size, Label, Detail, Tooltip, Shape).",
)
async def tableau_remove_encoding(params: RemoveEncodingInput) -> str:
    """Clear an encoding shelf of a worksheet.

    Returns:
        Markdown confirmation, or a one-line message when nothing was found or on error.
    """
    try:
        enc_type = params.encoding_type.lower()
        tag = _ENCODING_TAGS.get(enc_type)
        if tag is None:
            return (
                f"Error: Invalid encoding type '{params.encoding_type}'. "
                f"Use: {', '.join(_ENCODING_TAGS)}"
            )

        tree = _parse_workbook_for_edit(params.filepath)
        root = tree.getroot()

        ws = None
        for w in root.findall(".//worksheet"):
            if w.get("name") == params.worksheet_name:
                ws = w
                break
        if ws is None:
            return f"Error: Worksheet '{params.worksheet_name}' not found."

        removed = False
        for encodings in ws.findall(".//pane/encodings"):
            # <encoding attr=…> is the form earlier versions of this tool wrote
            for enc in list(encodings):
                if enc.tag == tag or (
                    enc.tag == "encoding"
                    and _ENCODING_TAGS.get(enc.get("attr", "")) == tag
                ):
                    encodings.remove(enc)
                    removed = True

        if not removed:
            return f"No '{params.encoding_type}' encoding found on worksheet '{params.worksheet_name}'."

        _store_workbook(params.filepath, tree)
        return (
            f"✅ Removed **{params.encoding_type}** encoding from **{params.worksheet_name}**\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist this change."
        )
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"


class SetColorPaletteInput(BaseModel):
    """Input for setting a worksheet's mark color or color palette."""

    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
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
)
async def tableau_set_color_palette(params: SetColorPaletteInput) -> str:
    """Set a worksheet's mark color or color palette in the sheet's mark style rule.

    Custom colours of a dimension become a workbook palette in <preferences>, named
    '<sheet> <field caption>'; those of a measure a nested custom palette.

    Returns:
        Markdown list of the changes, or a one-line message when nothing changed or on error.
    """
    try:
        custom = params.custom_colors or []
        try:
            if params.mark_color:
                _check_color(params.mark_color)
            for color in custom:
                _check_color(color)
        except ValueError as e:
            return f"Error: {e}"
        if params.palette_name and len(custom) > 1:
            return "Error: Give either palette_name or several custom_colors, not both."
        if params.palette_type not in _PALETTE_TYPES:
            return (
                f"Error: Invalid palette type '{params.palette_type}'. "
                f"Use: {', '.join(_PALETTE_TYPES)}"
            )

        tree = _parse_workbook_for_edit(params.filepath)
        root = tree.getroot()

        ws = None
        for w in root.findall(".//worksheet"):
            if w.get("name") == params.worksheet_name:
                ws = w
                break
        if ws is None:
            return f"Error: Worksheet '{params.worksheet_name}' not found."

        table = ws.find("table")
        if table is None:
            return "Error: No table element in worksheet."

        wants_palette = bool(params.palette_name) or len(custom) > 1
        field = _color_field(table) if wants_palette else None
        if wants_palette and field is None:
            return (
                f"Error: Worksheet '{params.worksheet_name}' has no color encoding; "
                "add a field to Color first."
            )

        changes = []
        mark_color = params.mark_color or (custom[0] if custom else None)
        if mark_color:
            rule = _table_style_rule(table, "mark")
            fmt = next(
                (f for f in rule.findall("format") if f.get("attr") == "mark-color"),
                None,
            )
            if fmt is None:
                fmt = etree.SubElement(rule, "format", attr="mark-color")
            fmt.set("value", mark_color)
            changes.append(f"Mark color → {mark_color}")

        if field is not None:
            enc = _palette_encoding(table, field)
            if params.palette_name:
                enc.set("palette", params.palette_name)
                changes.append(f"Palette → {params.palette_name}")
            elif field.endswith(":qk]"):
                enc.set("type", "custom-interpolated")
                palette = etree.SubElement(
                    enc, "color-palette", name="Custom", type=params.palette_type
                )
                for color in custom:
                    etree.SubElement(palette, "color").text = color
                changes.append(f"Custom colors ({len(custom)})")
            else:
                name = f"{params.worksheet_name} {_field_caption(table, field)}"
                _workbook_palette(root, name, custom)
                enc.set("palette", name)
                changes.append(f"Custom colors ({len(custom)}) → palette '{name}'")
            if params.reverse:
                enc.set("reverse", "true")
                changes.append("Reversed")

        if not changes:
            return "No changes specified. Provide mark_color, palette_name, or custom_colors."

        _store_workbook(params.filepath, tree)

        return (
            f"✅ Updated colors on worksheet **{params.worksheet_name}**\n\n"
            + "\n".join(f"- {c}" for c in changes)
            + "\n\n"
            "**Important:** Call `tableau_save_workbook` to persist this change."
        )
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"


class SetLegendInput(BaseModel):
    """Input for showing or hiding a worksheet legend."""

    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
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


def _legend_cards(
    cards: etree._Element, legend_type: str, column: str
) -> list[etree._Element]:
    """Return the cards of ``cards`` that show the legend of ``column``.

    Returns:
        The matching ``<card>`` elements.
    """
    return [
        card
        for card in cards.iter("card")
        if card.get("type") == legend_type and card.get("param") == column
    ]


def _add_legend_card(cards: etree._Element, legend_type: str, column: str) -> None:
    """Append the legend card in a new strip of the right edge, created when missing."""
    edge = next((e for e in cards.findall("edge") if e.get("name") == "right"), None)
    if edge is None:
        edge = etree.SubElement(cards, "edge")
        edge.set("name", "right")
    strip = etree.SubElement(edge, "strip")
    strip.set("size", "160")
    card = etree.SubElement(strip, "card")
    card.set("pane-specification-id", "0")
    card.set("param", column)
    card.set("type", legend_type)


def _remove_legend_cards(matches: list[etree._Element]) -> None:
    """Remove the cards, then each strip and edge they leave empty."""
    for card in matches:
        element = card
        parent = element.getparent()
        # card, then its strip, then its edge; <cards> itself stays
        while parent is not None:
            parent.remove(element)
            if len(parent) or parent.tag == "cards":
                break
            element, parent = parent, parent.getparent()


@mcp.tool(
    name="tableau_set_legend",
    description=(
        "Show or hide the legend card of a worksheet's color, size or shape encoding."
    ),
)
async def tableau_set_legend(params: SetLegendInput) -> str:
    """Show or hide the legend card of an encoding in the worksheet's window.

    Returns:
        Markdown confirmation, a one-line message when the legend already is as asked,
        or a one-line error message.
    """
    try:
        legend_type = params.legend_type.lower()
        if legend_type not in _LEGEND_TYPES:
            return (
                f"Error: Invalid legend type '{params.legend_type}'. "
                f"Use: {', '.join(_LEGEND_TYPES)}"
            )

        tree = _parse_workbook_for_edit(params.filepath)
        root = tree.getroot()

        ws = None
        for w in root.findall(".//worksheet"):
            if w.get("name") == params.worksheet_name:
                ws = w
                break
        if ws is None:
            return f"Error: Worksheet '{params.worksheet_name}' not found."

        column = _encoding_column(ws, legend_type)
        if column is None:
            return (
                f"Error: Worksheet '{params.worksheet_name}' has no {legend_type} "
                "encoding."
            )

        win = _worksheet_window(root, params.worksheet_name)
        cards = win.find("cards")
        if cards is None:
            cards = etree.Element("cards")
            win.insert(0, cards)
        matches = _legend_cards(cards, legend_type, column)

        if params.visible:
            if matches:
                return (
                    f"The {legend_type} legend on '{params.worksheet_name}' is "
                    "already shown."
                )
            _add_legend_card(cards, legend_type, column)
        else:
            if not matches:
                return (
                    f"The {legend_type} legend on '{params.worksheet_name}' is "
                    "already hidden."
                )
            _remove_legend_cards(matches)

        action = "Shown" if params.visible else "Hidden"
        _store_workbook(params.filepath, tree)
        return (
            f"✅ {action} **{legend_type}** legend on **{params.worksheet_name}**\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist."
        )
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"
