"""MCP tools that add and remove worksheet encodings and set color palettes and legends."""

from lxml import etree
from pydantic import BaseModel, Field

from tableau_local_mcp.app import mcp
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit, _store_workbook
from tableau_local_mcp.worksheet_xml import (
    _PANE_ORDER,
    _add_dependencies,
    _first_pane,
    _worksheet_window,
)
from tableau_local_mcp.xml_helpers import (
    _find_ws_datasource,
    _insert_in_order,
    _resolve_field_full,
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
        description="Palette type: 'ordered-sequential', 'ordered-diverging'",
    )
    custom_colors: list[str] | None = Field(
        default=None,
        description="List of hex colors (e.g., ['#1f77b4', '#ff7f0e']). First color also sets default mark color.",
    )
    mark_color: str | None = Field(
        default=None,
        description="Set the default mark color (hex, e.g., '#4e79a7'). Works even without a color encoding field.",
    )
    reverse: bool = Field(default=False, description="Reverse the color palette")


@mcp.tool(
    name="tableau_set_color_palette",
    description=(
        "Set colors on a worksheet. Can set the default mark color, "
        "a built-in palette, or custom hex colors on the color encoding."
    ),
)
async def tableau_set_color_palette(params: SetColorPaletteInput) -> str:
    """Set a worksheet's mark color or color palette.

    Returns:
        Markdown list of the changes, or a one-line message when nothing changed or on error.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        root = tree.getroot()

        # Find worksheet
        ws = None
        for w in root.findall(".//worksheet"):
            if w.get("name") == params.worksheet_name:
                ws = w
                break
        if ws is None:
            return f"Error: Worksheet '{params.worksheet_name}' not found."

        table = ws.find(".//table")
        if table is None:
            return "Error: No table element in worksheet."

        changes = []

        # 1. Set mark color in style-rule (works for any worksheet)
        color_to_set = params.mark_color
        if not color_to_set and params.custom_colors and len(params.custom_colors) > 0:
            color_to_set = params.custom_colors[0]

        if color_to_set:
            # Find or create style > style-rule[element='mark']
            style = ws.find("style")
            if style is None:
                style = etree.SubElement(ws, "style")

            mark_rule = None
            for rule in style.findall("style-rule"):
                if rule.get("element") == "mark":
                    mark_rule = rule
                    break

            if mark_rule is None:
                mark_rule = etree.SubElement(style, "style-rule")
                mark_rule.set("element", "mark")

            # Find or create the mark-color format
            color_fmt = None
            for fmt in mark_rule.findall("format"):
                if fmt.get("attr") == "mark-color":
                    color_fmt = fmt
                    break

            if color_fmt is None:
                color_fmt = etree.SubElement(mark_rule, "format")
                color_fmt.set("attr", "mark-color")

            color_fmt.set("value", color_to_set)
            changes.append(f"Mark color → {color_to_set}")

        # 2. Set palette on color encoding (if a field is on Color shelf)
        if params.palette_name or (
            params.custom_colors and len(params.custom_colors) > 1
        ):
            encoding_found = False
            for pane in table.findall(".//pane"):
                encodings = pane.find("encodings")
                if encodings is None:
                    continue

                for enc in encodings.findall("encoding"):
                    if enc.get("attr") == "color":
                        encoding_found = True

                        if params.palette_name:
                            enc.set("palette", params.palette_name)
                            changes.append(f"Palette → {params.palette_name}")

                        if params.reverse:
                            enc.set("reverse", "true")
                            changes.append("Reversed")
                        elif "reverse" in enc.attrib:
                            del enc.attrib["reverse"]

                        if params.palette_type:
                            enc.set("type", params.palette_type)

                        if params.custom_colors:
                            # Remove existing map entries
                            for mp in enc.findall("map"):
                                enc.remove(mp)
                            for color in params.custom_colors:
                                mp = etree.SubElement(enc, "map")
                                mp.set("to", color)
                            changes.append(
                                f"Custom colors ({len(params.custom_colors)})"
                            )
                        break
                if encoding_found:
                    break

            if not encoding_found:
                if params.palette_name:
                    changes.append(
                        f"⚠️ No color encoding field found — palette '{params.palette_name}' not applied. Add a field to Color first."
                    )
                if params.custom_colors and len(params.custom_colors) > 1:
                    changes.append(
                        "⚠️ Custom color map not applied — no color encoding field. Add a field to Color first."
                    )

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
