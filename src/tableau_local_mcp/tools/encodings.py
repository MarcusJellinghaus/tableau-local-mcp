"""MCP tools that add and remove worksheet encodings and set color palettes and legends."""

from collections.abc import Callable

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel, Field

from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.dashboard_xml import (
    _board_zones_note,
    _check_color,
    _remove_board_zones,
)
from tableau_local_mcp.field_lookup import _add_dependencies, _field_info
from tableau_local_mcp.field_reading import _instance_columns, _instance_label
from tableau_local_mcp.field_refs import _resolve_sheet_field
from tableau_local_mcp.filter_xml import _measure_names_filter, _shown_measures
from tableau_local_mcp.formula_text import _short_ref
from tableau_local_mcp.legend_xml import _LEGEND_TYPES, _legend_column, _legend_type
from tableau_local_mcp.models_common import WorkbookPath
from tableau_local_mcp.palette_xml import (
    _color_field,
    _measure_colors,
    _palette_encoding,
    _palette_name,
    _sheets_coloured_by,
    _sheets_showing,
    _workbook_palette,
)
from tableau_local_mcp.replies import _also, _reply
from tableau_local_mcp.tooltip_refs import (
    _none_refs,
    _on_other_shelf,
    _replaces_none,
    _swap_placeholder,
    _tooltip_info,
)
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit, _store_workbook
from tableau_local_mcp.worksheet_xml import (
    _PANE_ORDER,
    _add_right_card,
    _datasource_note,
    _find_cards,
    _find_worksheet_window,
    _first_pane,
    _remove_cards,
    _set_mark_labels,
    _worksheet_window,
)
from tableau_local_mcp.xml_helpers import (
    _find_ws_datasource,
    _is_aggregated_ref,
    _is_continuous,
    _ref_parts,
    _table_style_rule,
)
from tableau_local_mcp.xml_order import _insert_in_order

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


def _not_aggregated(column: etree._Element, ref: str) -> str:
    """Say what a field that isn't an aggregated measure is, for a refusal.

    Returns:
        'a continuous date', 'an unaggregated measure', 'a dimension', or
        'not an aggregated measure' when the column's role tells none of these.
    """
    if column.get("datatype") in ("date", "datetime") and ref.endswith(":qk]"):
        return "a continuous date"
    if column.get("role") == "measure":
        return "an unaggregated measure"
    if column.get("role") == "dimension":
        return "a dimension"
    return "not an aggregated measure"


def _drop_legends(
    root: etree._Element, ws: etree._Element, tag: str, old_refs: list[str]
) -> tuple[list[str], list[str]]:
    """Remove the sheet's legends of fields that left its ``tag`` encoding.

    A reference loses its legends only when no pane of the sheet still has it on
    that encoding, in the current or the old ``<encoding attr=…>`` form: the
    sheet's legend zones on every board (stories and device layouts included) and
    the legend card in the sheet's window. Other sheets' legends stay. Encodings
    without a legend (label, tooltip ...) change nothing.

    Returns:
        The labels of the boards whose zones went, for ``_board_zones_note``, and
        the repair notes of ``_remove_board_zones``.
    """
    if tag not in _LEGEND_TYPES:
        return [], []
    name = ws.get("name", "")
    # <encoding attr=…> is the form earlier versions of this tool wrote
    left = {
        e.get("column")
        for e in ws.findall(".//pane/encodings/*")
        if e.tag == tag
        or (e.tag == "encoding" and _ENCODING_TAGS.get(e.get("attr", "")) == tag)
    }
    win = _find_worksheet_window(root, name)
    cards = win.find("cards") if win is not None else None
    labels: list[str] = []
    notes: list[str] = []
    for ref in dict.fromkeys(old_refs):
        if not ref or ref in left:
            continue
        if cards is not None:
            _remove_cards(_find_cards(cards, tag, ref))
        board_labels, repairs = _remove_board_zones(
            root, f"{tag}-legend", ref, name=name
        )
        labels += board_labels
        notes += repairs
    return labels, notes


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
        description="Aggregation: 'sum', 'avg', 'min', 'max', 'count', 'countd', 'median', 'none'. Auto-detected if omitted. On Tooltip a dimension takes min or max, else ATTR.",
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

    A dimension written aggregated on Tooltip replaces the field's ``none:`` there, in
    every pane, and its placeholders in the custom tooltip text, unless that ``none:``
    is on another shelf of the sheet.

    Returns:
        One line: added or replaced, the encoding and the resolved field in short form
        (``sum:Amount:qk``), plus the boards that lost the replaced field's legend
        and the datasource the tool picked among several; or a "No change" line when
        the field already is on the shelf.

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

    info = _resolve_sheet_field(
        root,
        params.field_name,
        ds,
        ds_param=True,
        extra_prefixes=("attr",) if tag == "tooltip" else (),
    )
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
    tip_notes: list[str] = []
    if tag == "tooltip":
        info, tip_notes = _tooltip_info(info, ds_name, view, agg)
    ref = info["qualified_ref"]
    if tag == "wedge-size" and not _is_aggregated_ref(ref):
        raise ToolFailure(
            "Angle needs an aggregated measure; "
            f"'{params.field_name}' is {_not_aggregated(info['column_elem'], ref)}."
        )

    pane = _first_pane(table)
    encodings = pane.find("encodings")
    if encodings is None:
        encodings = _insert_in_order(pane, "encodings", _PANE_ORDER)

    replaced = False
    old_refs: list[str] = []
    if tag == "tooltip" and _replaces_none(info):
        # The field's none: on Tooltip draws nothing; the new reference replaces it
        olds = _none_refs(info)
        removed = [
            e
            for e in ws.iterfind(".//pane/encodings/tooltip")
            if e.get("column") in olds
        ]
        for e in removed:
            parent = e.getparent()
            if parent is not None:
                parent.remove(e)
        swapped = [
            old
            for old in olds
            if not _on_other_shelf(table, old) and _swap_placeholder(table, old, ref)
        ]
        replaced = bool(removed or swapped)
    same = encodings.findall(tag)
    present = False
    if tag in _REPEATABLE:
        present = any(e.get("column") == ref for e in same)
        if present and not replaced:
            return _reply(
                f"No change: '{params.field_name}' is already on the {enc_type} "
                f"shelf of '{params.worksheet_name}'."
            )
    else:
        for existing in same:
            old_refs.append(existing.get("column", ""))
            encodings.remove(existing)
            replaced = True

    if not present:
        etree.SubElement(encodings, tag, column=ref)
    if tag == "text":
        # Tableau draws the label values only when the pane shows mark labels
        _set_mark_labels(pane, True)
    labels, repairs = _drop_legends(root, ws, tag, old_refs)
    notes = _add_dependencies(view, ds, [info])

    _store_workbook(params.filepath, tree)

    verb = "Replaced" if replaced else "Added"
    return _reply(
        f"{verb} {enc_type} {_short_ref(ref)} on '{params.worksheet_name}'.",
        *notes,
        *tip_notes,
        _also("removed", [_board_zones_note(labels, "legend")]),
        *repairs,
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
        One line naming the cleared encoding and the worksheet, plus the boards
        that lost its legend.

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
    root = tree.getroot()
    ws = _find_worksheet(root, params.worksheet_name)

    removed = False
    old_refs: list[str] = []
    for encodings in ws.findall(".//pane/encodings"):
        hit = False
        # <encoding attr=…> is the form earlier versions of this tool wrote; it
        # also kept its field in column
        for enc in list(encodings):
            if enc.tag == tag or (
                enc.tag == "encoding" and _ENCODING_TAGS.get(enc.get("attr", "")) == tag
            ):
                old_refs.append(enc.get("column", ""))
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

    labels, repairs = _drop_legends(root, ws, tag, old_refs)
    _store_workbook(params.filepath, tree)
    return _reply(
        f"Removed {enc_type} from '{params.worksheet_name}'.",
        _also("removed", [_board_zones_note(labels, "legend")]),
        *repairs,
    )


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
            "List of #RRGGBB colors. On a sheet colored by Measure Names that lists "
            "its measures: one per measure, in their order. Otherwise, without "
            "mark_color, the first color also sets the mark color; two or more need "
            "a field on Color and can't come with palette_name."
        ),
    )
    mark_color: str | None = Field(
        default=None,
        description="Set the default mark color (#RRGGBB, e.g., '#4e79a7'). Works even without a color encoding field.",
    )
    reverse: bool = Field(default=False, description="Reverse the color palette")


_PALETTE_TYPES = ("regular", "ordered-sequential", "ordered-diverging")


@mcp.tool(
    name="tableau_set_color_palette",
    description=(
        "Set the default mark color, a built-in palette or custom hex colors of a "
        "worksheet. A palette of a text (not continuous) field applies to every sheet "
        "colored by that field."
    ),
    annotations=tool_labels(read_only=False, destructive=True, idempotent=True),
)
async def tableau_set_color_palette(params: SetColorPaletteInput) -> str:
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
            palette has no color encoding to go on, the colours don't match the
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

    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()
    ws = _find_worksheet(root, params.worksheet_name)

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

    _store_workbook(params.filepath, tree)

    if new_palette:
        head += f", new palette '{new_palette}'"
    return _reply(head + ".", _also("changes", others))


def _listed_measures(
    table: etree._Element, field: str | None, label: Callable[[str], str]
) -> list[str] | None:
    """The measures a sheet coloured by Measure Names lists in its filter, in order.

    Returns:
        The measure refs, or None when ``field`` isn't Measure Names, or the sheet
        has no Measure Names filter or one that doesn't list them ("all", "all
        except").
    """
    if field is None or not field.endswith("].[:Measure Names]"):
        return None
    view = table.find("view")
    filt = _measure_names_filter(view)
    if view is None or filt is None:
        return None
    return _shown_measures(view, filt, label)


class SetLegendInput(BaseModel):
    """Input for showing or hiding a worksheet legend."""

    filepath: WorkbookPath
    worksheet_name: str = Field(..., description="Name of the worksheet")
    legend_type: str = Field(
        default="color", description="Legend type: 'color', 'size', 'shape'"
    )
    visible: bool = Field(default=True, description="True to show, False to hide")


@mcp.tool(
    name="tableau_set_legend",
    description=(
        "Show or hide the legend card of a worksheet's color, size or shape encoding,"
        " on the sheet only; for a dashboard use tableau_add_dashboard_filter with"
        " legend_type."
    ),
    annotations=tool_labels(read_only=False, destructive=False, idempotent=True),
)
async def tableau_set_legend(params: SetLegendInput) -> str:
    """Show or hide the legend card of an encoding in the worksheet's window.

    An unknown legend type or worksheet, or a sheet without that encoding, fails
    with the ``ToolFailure`` of ``_legend_type``, ``_find_worksheet`` or
    ``_legend_column``; the message says why.

    Returns:
        One line naming the worksheet, or a "No change" line when the legend already is
        as asked.
    """
    legend_type = _legend_type(params.legend_type)

    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()
    ws = _find_worksheet(root, params.worksheet_name)

    column = _legend_column(ws, legend_type)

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
