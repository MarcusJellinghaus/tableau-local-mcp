"""MCP tools that add and remove worksheet encodings and show or hide their legends."""

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import Field

from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.dashboard_xml import _board_zones_note, _remove_board_zones
from tableau_local_mcp.field_lookup import _add_dependencies, _field_info
from tableau_local_mcp.field_refs import _resolve_sheet_field
from tableau_local_mcp.formula_text import _short_ref
from tableau_local_mcp.legend_xml import _LEGEND_TYPES, _legend_column, _legend_type
from tableau_local_mcp.models_common import ToolInput, WorkbookPath
from tableau_local_mcp.replies import _also, _reply
from tableau_local_mcp.sheet_lookup import _worksheet_named
from tableau_local_mcp.tooltip_refs import (
    _none_refs,
    _on_other_shelf,
    _replaces_none,
    _swap_placeholder,
    _tooltip_info,
)
from tableau_local_mcp.workbook_io import (
    _parse_workbook_for_edit,
    _store_workbook,
    _tree_hash,
)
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
from tableau_local_mcp.xml_helpers import _find_ws_datasource, _is_aggregated_ref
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


def _hidden_legend_note(
    root: etree._Element, ws: etree._Element, tag: str, ref: str
) -> str:
    """Say that the sheet shows no legend card for ``ref`` on its ``tag`` encoding.

    Returns:
        The note naming modify_legend, or "" when the sheet's window has that card or
        the encoding has no legend.
    """
    if tag not in _LEGEND_TYPES:
        return ""
    win = _find_worksheet_window(root, ws.get("name", ""))
    cards = win.find("cards") if win is not None else None
    if cards is not None and _find_cards(cards, tag, ref):
        return ""
    return f"The {tag} legend is hidden; modify_legend shows it."


class AddEncodingInput(ToolInput):
    """Input for placing a field on an encoding shelf of a worksheet."""

    file_path: WorkbookPath
    worksheet_name: str = Field(..., description="Name of the worksheet")
    mark_property: str = Field(
        ...,
        description="color, size, angle (a pie's slices), label, detail, tooltip, shape or text",
    )
    field_name: str = Field(
        ...,
        description="Field to place on the mark property (e.g., 'Profit', 'Category')",
    )
    aggregation: str | None = Field(
        default=None,
        description="Aggregation: 'sum', 'avg', 'min', 'max', 'count', 'countd', 'median', 'none'. Auto-detected if omitted. On Tooltip a dimension takes min or max, else ATTR; a measure can't take 'none'.",
    )
    data_source_name: str | None = Field(
        default=None, description="Datasource name (auto-detects from worksheet)"
    )


@mcp.tool(
    description=(
        "Put a field on a marks-card shelf of a worksheet: Color, Size, Angle (a pie's "
        "slices; needs a measure), Label, Detail, Tooltip, Shape. Detail and Tooltip hold "
        "several fields; the others one, which a new field replaces."
    ),
    annotations=tool_labels(read_only=False, destructive=False, idempotent=True),
)
async def add_mark_property(params: AddEncodingInput) -> str:
    """Place a field on a mark property of a worksheet.

    A dimension written aggregated on Tooltip replaces the field's ``none:`` there, in
    every pane, and its placeholders in the custom tooltip text, unless that ``none:``
    is on another shelf of the sheet.

    Returns:
        One line: added, or replaced with the old references, the mark property and the
        resolved field in short form (``sum:Amount:qk``), plus the boards that lost the
        replaced field's legend and the datasource the tool picked among several. For a
        field already on the shelf, the line says what else changed (mark labels
        turned on, field definitions completed), or "No change" when the call would
        leave the workbook as it is. Each says when the sheet shows no legend for the
        field on Color, Size or Shape.

    Raises:
        ToolFailure: If the mark property, aggregation, worksheet or field is not
            valid, the angle field is not aggregated, or the field is a bin, a date
            part, a set, a group or a measure without aggregation on Tooltip, where
            Tableau draws no chart; the message says why.
    """
    enc_type = params.mark_property.lower()
    tag = _ENCODING_TAGS.get(enc_type)
    if tag is None:
        raise ToolFailure(
            f"Invalid mark_property '{params.mark_property}'. "
            f"Use: {', '.join(_ENCODING_TAGS)}"
        )
    agg = params.aggregation.lower() if params.aggregation else None
    if agg is not None and agg not in _AGG_PREFIX:
        raise ToolFailure(
            f"Unknown aggregation '{params.aggregation}'. Use: {', '.join(_AGG_PREFIX)}"
        )

    tree = _parse_workbook_for_edit(params.file_path)
    root = tree.getroot()
    ws = _worksheet_named(root, params.worksheet_name)
    params.worksheet_name = ws.get("name", "")

    table = ws.find("table")
    view = table.find("view") if table is not None else None
    if table is None or view is None:
        raise ToolFailure("No table element in worksheet.")

    ds, ds_name = _find_ws_datasource(root, ws, params.data_source_name)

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
        info, tip_notes = _tooltip_info(info, ds_name, agg)
    ref = info["qualified_ref"]
    if tag == "wedge-size" and not _is_aggregated_ref(ref):
        raise ToolFailure(
            "Angle needs an aggregated measure; "
            f"'{params.field_name}' is {_not_aggregated(info['column_elem'], ref)}."
        )

    before = _tree_hash(tree)
    pane = _first_pane(table)
    encodings = pane.find("encodings")
    if encodings is None:
        encodings = _insert_in_order(pane, "encodings", _PANE_ORDER)

    # The references the new one replaces
    olds: list[str] = []
    old_refs: list[str] = []
    if tag == "tooltip" and _replaces_none(info):
        # The field's none: on Tooltip draws nothing; the new reference replaces it
        nones = _none_refs(info)
        removed = [
            e
            for e in ws.iterfind(".//pane/encodings/tooltip")
            if e.get("column") in nones
        ]
        for e in removed:
            parent = e.getparent()
            if parent is not None:
                parent.remove(e)
        swapped = [
            old
            for old in nones
            if not _on_other_shelf(table, old) and _swap_placeholder(table, old, ref)
        ]
        olds = list(dict.fromkeys([str(e.get("column")) for e in removed] + swapped))
    unchanged = (
        f"No change: '{params.field_name}' is already on the {enc_type} "
        f"shelf of '{params.worksheet_name}'."
    )
    same = encodings.findall(tag)
    if tag in _REPEATABLE:
        present = any(e.get("column") == ref for e in same)
        if present and not olds:
            return _reply(unchanged)
    else:
        # A shelf that holds just this field keeps its element: appending it anew
        # would reorder the encodings
        present = [e.get("column") for e in same] == [ref]
        if not present:
            for existing in same:
                old_refs.append(existing.get("column", ""))
                encodings.remove(existing)
            olds = [old for old in dict.fromkeys(old_refs) if old not in ("", ref)]

    if not present:
        etree.SubElement(encodings, tag, column=ref)
    shows_labels = pane.find(
        "style/style-rule[@element='mark']"
        "/format[@attr='mark-labels-show'][@value='true']"
    )
    # Tableau draws the label values only when the pane shows mark labels. Setting
    # them again would move the format behind the others of its rule.
    turns_labels_on = tag == "text" and shows_labels is None
    if turns_labels_on:
        _set_mark_labels(pane, True)
    labels, repairs = _drop_legends(root, ws, tag, old_refs)
    notes = _add_dependencies(view, ds, [info])
    legend_note = _hidden_legend_note(root, ws, tag, ref)

    if _tree_hash(tree) == before:
        return _reply(unchanged, legend_note)
    _store_workbook(params.file_path, tree)

    short = _short_ref(ref)
    if olds:
        replaced = ", ".join(map(_short_ref, olds))
        change = f"Replaced {enc_type} {replaced} with {short}"
    elif not present:
        change = f"Added {enc_type} {short}"
    elif turns_labels_on:
        change = f"Turned on mark labels for {enc_type} {short}"
    else:
        change = f"Updated the field definitions for {enc_type} {short}"
    return _reply(
        f"{change} on '{params.worksheet_name}'.",
        *notes,
        *tip_notes,
        _also("removed", [_board_zones_note(labels, "legend")]),
        *repairs,
        legend_note,
        _datasource_note(root, params.data_source_name, ds),
    )


class RemoveEncodingInput(ToolInput):
    """Input for clearing an encoding shelf of a worksheet."""

    file_path: WorkbookPath
    worksheet_name: str = Field(..., description="Name of the worksheet")
    mark_property: str = Field(
        ...,
        description="color, size, angle (a pie's slices), label, detail, tooltip, shape or text",
    )


@mcp.tool(
    description="Clear a marks-card shelf of a worksheet (Color, Size, Angle, Label, Detail, Tooltip, Shape).",
    annotations=tool_labels(read_only=False, destructive=True, idempotent=True),
)
async def remove_mark_property(params: RemoveEncodingInput) -> str:
    """Clear a mark property of a worksheet.

    Returns:
        One line naming the cleared mark property and the worksheet, plus the boards
        that lost its legend.

    Raises:
        ToolFailure: If the mark property or worksheet is not valid, or the shelf
            is empty; the message says why.
    """
    enc_type = params.mark_property.lower()
    tag = _ENCODING_TAGS.get(enc_type)
    if tag is None:
        raise ToolFailure(
            f"Invalid mark_property '{params.mark_property}'. "
            f"Use: {', '.join(_ENCODING_TAGS)}"
        )

    tree = _parse_workbook_for_edit(params.file_path)
    root = tree.getroot()
    ws = _worksheet_named(root, params.worksheet_name)
    params.worksheet_name = ws.get("name", "")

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
            f"No field on mark property '{params.mark_property}' of worksheet "
            f"'{params.worksheet_name}'."
        )

    labels, repairs = _drop_legends(root, ws, tag, old_refs)
    _store_workbook(params.file_path, tree)
    return _reply(
        f"Removed {enc_type} from '{params.worksheet_name}'.",
        _also("removed", [_board_zones_note(labels, "legend")]),
        *repairs,
    )


class SetLegendInput(ToolInput):
    """Input for showing or hiding a worksheet legend."""

    file_path: WorkbookPath
    worksheet_name: str = Field(..., description="Name of the worksheet")
    mark_property: str = Field(..., description="Legend type: 'color', 'size', 'shape'")
    visible: bool = Field(default=True, description="True to show, False to hide")


@mcp.tool(
    description=(
        "Show or hide the legend card of a worksheet's color, size or shape mark property,"
        " on the sheet only; for a dashboard use add_dashboard_item with"
        " item_type 'legend'."
    ),
    annotations=tool_labels(read_only=False, destructive=False, idempotent=True),
)
async def modify_legend(params: SetLegendInput) -> str:
    """Show or hide the legend card of a mark property in the worksheet's window.

    An unknown legend type or worksheet, or a sheet without a field there, fails
    with the ``ToolFailure`` of ``_legend_type``, ``_worksheet_named`` or
    ``_legend_column``; the message says why.

    Returns:
        One line naming the worksheet, or a "No change" line when the legend already is
        as asked.
    """
    legend_type = _legend_type(params.mark_property)

    tree = _parse_workbook_for_edit(params.file_path)
    root = tree.getroot()
    ws = _worksheet_named(root, params.worksheet_name)
    params.worksheet_name = ws.get("name", "")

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

    _store_workbook(params.file_path, tree)
    return _reply(f"Set legend on '{params.worksheet_name}'.")
