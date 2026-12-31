"""MCP tools that add and remove reference lines and annotations and add totals."""

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import ConfigDict, Field

from tableau_local_mcp.annotation_xml import _add_corners
from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.dashboard_xml import (
    _add_formatted_text,
    _check_color,
    _check_font,
)
from tableau_local_mcp.field_lookup import _check_sheet_fields
from tableau_local_mcp.field_refs import _resolve_sheet_field
from tableau_local_mcp.models_common import (
    RemoveAll,
    ToolInput,
    WorkbookPath,
    _removal_target,
)
from tableau_local_mcp.replies import _count, _reply
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit, _store_workbook
from tableau_local_mcp.worksheet_xml import _TABLE_ORDER
from tableau_local_mcp.xml_helpers import (
    _check_formula,
    _find_ws_datasource,
    _table_style_rule,
)
from tableau_local_mcp.xml_order import _insert_in_order

_FORMULAS = {"average", "median", "min", "max", "sum", "total", "custom"}
_SCOPES = {"per-table", "per-pane", "per-cell"}
_LABEL_TYPES = {"automatic", "custom", "value", "computation", "none"}
# Children of <pane> that the schema places after <reference-line>.
_AFTER_REFERENCE_LINES = ("customized-tooltip", "customized-label", "style")


class AddReferenceLineInput(ToolInput):
    """Input for adding a reference line to a worksheet."""

    filepath: WorkbookPath
    worksheet_name: str = Field(..., description="Name of the worksheet")
    axis_field: str = Field(
        ..., description="Field on the axis to attach to (e.g., 'Sales')"
    )
    formula: str = Field(
        default="average",
        description="Formula: 'average', 'median', 'min', 'max', 'sum', 'total', 'custom'",
    )
    custom_value: float | None = Field(
        default=None,
        description=(
            "Required for 'custom': the fixed value for the line (0 is valid). "
            "Ignored for other formulas."
        ),
    )
    label_type: str = Field(
        default="automatic",
        description=(
            "Label, one of: 'automatic', 'custom', 'value', 'computation', 'none'"
        ),
    )
    label_text: str | None = Field(
        default=None, description="Custom label text (use <Value> for computed value)"
    )
    scope: str = Field(
        default="per-table",
        description="Scope, one of: 'per-table', 'per-pane', 'per-cell'",
    )
    line_color: str | None = Field(
        default=None,
        description="Line color, #RRGGBB or #AARRGGBB (e.g., '#ff0000')",
    )
    fill_above: str | None = Field(
        default=None,
        description=(
            "Fill color above line, #RRGGBB or #AARRGGBB. "
            "Use '#00000000' for transparent."
        ),
    )
    fill_below: str | None = Field(
        default=None,
        description=(
            "Fill color below line, #RRGGBB or #AARRGGBB. "
            "Use '#00000000' for transparent."
        ),
    )
    datasource_name: str | None = Field(
        default=None, description="Datasource name (auto-detects)"
    )


@mcp.tool(
    name="tableau_add_reference_line",
    description=(
        "Add a reference line, band, or distribution to a worksheet axis. "
        "Supports average, median, min, max, constant lines and fill bands."
    ),
    annotations=tool_labels(read_only=False, destructive=False, idempotent=False),
)
async def tableau_add_reference_line(params: AddReferenceLineInput) -> str:
    """Add a reference line to a worksheet.

    Returns:
        One-line confirmation with the new line's id, which
        tableau_remove_reference_line takes.

    Raises:
        ToolFailure: If the worksheet, field or pane is missing or an option is
            invalid; the message says why.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()

    ws = None
    for w in root.findall(".//worksheet"):
        if w.get("name") == params.worksheet_name:
            ws = w
            break
    if ws is None:
        raise ToolFailure(f"Worksheet '{params.worksheet_name}' not found.")

    _check_formula(params.formula)
    if params.formula not in _FORMULAS:
        raise ToolFailure(
            f"Unknown formula '{params.formula}'. "
            f"Use one of: {', '.join(sorted(_FORMULAS))}."
        )
    if params.formula == "custom" and params.custom_value is None:
        raise ToolFailure("Formula 'custom' needs custom_value.")
    for value, allowed, name in (
        (params.scope, _SCOPES, "scope"),
        (params.label_type, _LABEL_TYPES, "label_type"),
    ):
        if value not in allowed:
            raise ToolFailure(
                f"Unknown {name} '{value}'. Use one of: {', '.join(sorted(allowed))}."
            )
    for colour in (params.line_color, params.fill_above, params.fill_below):
        if colour:
            _check_color(colour, alpha=True)

    table = ws.find(".//table")
    if table is None:
        raise ToolFailure("No table element.")

    ds, _ = _find_ws_datasource(root, ws, params.datasource_name)
    info = _resolve_sheet_field(root, params.axis_field, ds, ds_param=True)
    if info is None:
        raise ToolFailure(f"Field '{params.axis_field}' not found.")
    set_elem = info["column_elem"]
    if set_elem.tag == "group":
        label = set_elem.get("caption") or info["internal_name"]
        raise ToolFailure(
            f"'{label}' is a set and has no axis. "
            "A reference line needs a measure on Rows or Columns."
        )
    notes = _check_sheet_fields([info])
    ref = info["qualified_ref"]

    panes = table.findall(".//pane")
    if not panes:
        raise ToolFailure(f"Worksheet '{params.worksheet_name}' has no pane.")
    pane = next(
        (p for p in panes if ref in (p.get("x-axis-name"), p.get("y-axis-name"))),
        panes[0],
    )

    existing = list(ws.iter("reference-line"))
    ids = {line.get("id") for line in existing}
    n = 0
    while f"refline{n}" in ids:
        n += 1
    ref_id = f"refline{n}"
    # One above the highest, so a removed line never leaves a z-order to repeat.
    z_order = 1 + max(
        (
            int(z)
            for line in pane.iter("reference-line")
            if (z := line.get("z-order", "")).isdigit()
        ),
        default=0,
    )

    rl = etree.Element("reference-line")
    rl.set("id", ref_id)
    rl.set("axis-column", ref)
    rl.set("value-column", ref)
    rl.set("scope", params.scope)
    rl.set("label-type", params.label_type)
    rl.set("z-order", str(z_order))
    if params.formula == "custom":
        rl.set("formula", "constant")
        rl.set("value", str(params.custom_value))
    else:
        rl.set("formula", params.formula)
    rl.set("enable-instant-analytics", "true")

    if params.label_text:
        rl.set("label", params.label_text)
        rl.set("label-type", "custom")

    formats = [
        (attr, colour)
        for attr, colour in (
            ("stroke-color", params.line_color),
            ("fill-above", params.fill_above),
            ("fill-below", params.fill_below),
        )
        if colour
    ]
    for attr, _ in formats:
        if attr != "stroke-color":
            rl.set(attr, "true")

    after = next((child for child in pane if child.tag in _AFTER_REFERENCE_LINES), None)
    if after is not None:
        after.addprevious(rl)
    else:
        pane.append(rl)

    if formats:
        rule = _table_style_rule(table, "refline")
        for attr, colour in formats:
            etree.SubElement(rule, "format", attr=attr, id=ref_id, value=colour)

    _store_workbook(params.filepath, tree)
    return _reply(f"Added {ref_id} on '{params.worksheet_name}'.", *notes)


class RemoveReferenceLineInput(ToolInput):
    """Input for removing reference lines from a worksheet."""

    filepath: WorkbookPath
    worksheet_name: str = Field(..., description="Name of the worksheet")
    refline_id: str | None = Field(
        default=None,
        description="Reference line ID to remove (e.g., 'refline0')",
    )
    remove_all: RemoveAll = False


@mcp.tool(
    name="tableau_remove_reference_line",
    description="Remove a reference line from a worksheet: give refline_id, or remove_all=true for all lines.",
    annotations=tool_labels(read_only=False, destructive=True, idempotent=True),
)
async def tableau_remove_reference_line(params: RemoveReferenceLineInput) -> str:
    """Remove reference lines from a worksheet.

    Returns:
        One-line confirmation with the number of lines removed.

    Raises:
        ToolFailure: If the worksheet is missing, no reference line matches, or not
            exactly one of refline_id and remove_all is given; the message says why.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()

    ws = None
    for w in root.findall(".//worksheet"):
        if w.get("name") == params.worksheet_name:
            ws = w
            break
    if ws is None:
        raise ToolFailure(f"Worksheet '{params.worksheet_name}' not found.")

    lines = ws.findall(".//reference-line")
    existing = [i for line in lines if (i := line.get("id"))]
    if without_id := len(lines) - len(existing):
        existing.append(f"{without_id} without an id (only removed with remove_all)")
    target = _removal_target(
        params.refline_id,
        params.remove_all,
        existing,
        f"reference lines on '{params.worksheet_name}'",
        "refline_id",
        nothing="No reference lines found to remove.",
    )

    removed_ids: set[str] = set()
    removed = 0
    for rl in lines:
        if target is None or rl.get("id") == target:
            parent = rl.getparent()
            if parent is not None:
                parent.remove(rl)
            rl_id = rl.get("id")
            if rl_id is not None:
                removed_ids.add(rl_id)
            removed += 1

    if removed == 0:
        raise ToolFailure("No reference lines found to remove.")

    # Line formats sit in <table><style>, or in <worksheet><style> from older versions.
    for fmt in ws.findall(".//style-rule[@element='refline']/format"):
        if fmt.get("id") in removed_ids:
            rule = fmt.getparent()
            if rule is not None:
                rule.remove(fmt)

    _store_workbook(params.filepath, tree)
    return _reply(
        f"Removed {_count(removed, 'reference line')} from '{params.worksheet_name}'."
    )


class AddAnnotationInput(ToolInput):
    """Input for adding an annotation to a worksheet."""

    filepath: WorkbookPath
    worksheet_name: str = Field(..., description="Name of the worksheet")
    text: str = Field(..., description="Annotation text. Use <field> for dynamic refs.")
    annotation_type: str = Field(default="area", description="Only 'area' is supported")
    rows_position: list[str | float] | None = Field(
        default=None,
        description=(
            "Note's place on Rows, from top to bottom: one or two values of its text "
            "field, or two numbers of its measure axis. Needed when Rows holds a field."
        ),
    )
    cols_position: list[str | float] | None = Field(
        default=None,
        description=(
            "Note's place on Columns, from left to right: one or two values of its text "
            "field, or two numbers of its measure axis. Needed when Columns holds a field."
        ),
    )
    x: float | None = Field(
        default=None,
        description="Text position in the note, 0–1, default 0.5",
    )
    y: float | None = Field(
        default=None,
        description="Text position in the note, 0–1, default 0.5",
    )
    font_size: str | None = Field(default=None, description="Font size (e.g., '10')")
    font_color: str | None = Field(default=None, description="Font color hex")


@mcp.tool(
    name="tableau_add_annotation",
    description=(
        "Add an area note to a worksheet at the Rows/Columns values given. "
        "The box doesn't grow: give long text a wider range."
    ),
    annotations=tool_labels(read_only=False, destructive=False, idempotent=False),
)
async def tableau_add_annotation(params: AddAnnotationInput) -> str:
    """Add an area annotation to a worksheet's table.

    It gets the lowest free id and corners tied to the shelf values given.

    Returns:
        One-line confirmation naming the worksheet, plus a sentence when the note
        is tied to text values.

    Raises:
        ToolFailure: If the type, font or position is invalid or the worksheet or
            its table is missing; the message says why.
    """
    if params.annotation_type != "area":
        raise ToolFailure(
            f"Annotation type '{params.annotation_type}' needs a target "
            "mark, which this tool can't set; use 'area'."
        )
    _check_font(params.font_size, params.font_color)

    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()

    ws = None
    for w in root.findall(".//worksheet"):
        if w.get("name") == params.worksheet_name:
            ws = w
            break
    if ws is None:
        raise ToolFailure(f"Worksheet '{params.worksheet_name}' not found.")

    table = ws.find(".//table")
    if table is None:
        raise ToolFailure("No table element.")

    annotations = table.find("annotations")
    if annotations is None:
        annotations = _insert_in_order(table, "annotations", _TABLE_ORDER)

    used = {int(i) for a in ws.iter("annotation") if (i := a.get("id", "")).isdigit()}
    anno_id = min(set(range(len(used) + 1)) - used)
    anno = etree.SubElement(
        annotations, "annotation", {"class": "area", "id": str(anno_id)}
    )
    _add_formatted_text(anno, params.text, params.font_size, params.font_color)
    shows_value = _add_corners(anno, table, params.rows_position, params.cols_position)
    etree.SubElement(
        anno,
        "text",
        x=str(0.5 if params.x is None else params.x),
        y=str(0.5 if params.y is None else params.y),
    )

    _store_workbook(params.filepath, tree)
    return _reply(
        f"Added annotation on '{params.worksheet_name}'.",
        "It shows only where those values are on the sheet." if shows_value else "",
    )


class RemoveAnnotationInput(ToolInput):
    """Input for removing annotations from a worksheet."""

    filepath: WorkbookPath
    worksheet_name: str = Field(..., description="Name of the worksheet")
    text_match: str | None = Field(
        default=None, description="Removes every annotation containing this text"
    )
    remove_all: RemoveAll = False


@mcp.tool(
    name="tableau_remove_annotation",
    description=(
        "Remove annotations from a worksheet: give text_match to remove every "
        "annotation containing it, or remove_all=true for all."
    ),
    annotations=tool_labels(read_only=False, destructive=True, idempotent=True),
)
async def tableau_remove_annotation(params: RemoveAnnotationInput) -> str:
    """Remove annotations from a worksheet.

    Returns:
        One-line confirmation with the number of annotations removed.

    Raises:
        ToolFailure: If the worksheet is missing, no annotation matches, or not
            exactly one of text_match and remove_all is given; the message says why.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()

    ws = None
    for w in root.findall(".//worksheet"):
        if w.get("name") == params.worksheet_name:
            ws = w
            break
    if ws is None:
        raise ToolFailure(f"Worksheet '{params.worksheet_name}' not found.")

    texts = {
        anno: "".join(r.text or "" for r in anno.findall(".//run"))
        for anno in ws.findall(".//annotations/annotation")
    }
    target = _removal_target(
        params.text_match,
        params.remove_all,
        [f"'{text}'" for text in texts.values()],
        f"annotations on '{params.worksheet_name}'",
        "text_match",
        nothing="No matching annotations found.",
    )

    removed = 0
    for annotations in ws.findall(".//annotations"):
        for anno in list(annotations.findall("annotation")):
            if target is None or target.lower() in texts[anno].lower():
                annotations.remove(anno)
                removed += 1
        # The schema has no empty <annotations>.
        parent = annotations.getparent()
        if annotations.find("annotation") is None and parent is not None:
            parent.remove(annotations)

    if removed == 0:
        raise ToolFailure("No matching annotations found.")

    _store_workbook(params.filepath, tree)
    return _reply(
        f"Removed {_count(removed, 'annotation')} from '{params.worksheet_name}'."
    )


class AddTotalsInput(ToolInput):
    """Input for safely injecting Grand Totals into a worksheet."""

    model_config = ConfigDict(str_strip_whitespace=True)
    filepath: WorkbookPath
    worksheet_name: str = Field(
        ..., description="Name of the worksheet to add totals to", min_length=1
    )
    row_totals: bool | None = Field(
        default=None,
        description="Grand Totals for rows: true adds, false removes, left out keeps",
    )
    col_totals: bool | None = Field(
        default=None,
        description="Grand Totals for columns: true adds, false removes, left out keeps",
    )


@mcp.tool(
    name="tableau_add_totals",
    annotations=tool_labels(
        read_only=False, destructive=True, idempotent=True, title="Add Grand Totals"
    ),
)
async def tableau_add_totals(params: AddTotalsInput) -> str:
    """Add or remove the grand totals of a worksheet; give row_totals, col_totals or both.

    Sets the ``total`` attribute of the Columns shelf (row totals) and of the Rows
    shelf (column totals): True adds it, False removes it, a side left out stays. A
    missing shelf is created at its place in the table only to set a total.

    Returns:
        One line naming the sides switched on or off, or "No change: ..." when
        there were no totals to remove.

    Raises:
        ToolFailure: If neither side is given or the worksheet or its table is
            missing; the message says why.
    """
    if params.row_totals is None and params.col_totals is None:
        raise ToolFailure("Nothing to change: give row_totals or col_totals.")

    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()

    ws = None
    for w in root.findall(".//worksheet"):
        if w.get("name") == params.worksheet_name:
            ws = w
            break
    if ws is None:
        raise ToolFailure(f"Worksheet '{params.worksheet_name}' not found.")

    table = ws.find("table")
    if table is None:
        raise ToolFailure(f"Worksheet '{params.worksheet_name}' has no <table> object.")

    given = [
        (tag, side, on)
        for tag, side, on in (
            ("cols", "row", params.row_totals),
            ("rows", "column", params.col_totals),
        )
        if on is not None
    ]
    changes = False
    for tag, _, on in given:
        shelf = table.find(tag)
        if shelf is None:
            if not on:
                continue
            shelf = _insert_in_order(table, tag, _TABLE_ORDER)
        if on:
            shelf.set("total", "true")
            changes = True
        elif shelf.get("total") is not None:
            del shelf.attrib["total"]
            changes = True

    if not changes:
        side = f"{given[0][1]} " if len(given) == 1 else ""
        return _reply(
            f"No change: '{params.worksheet_name}' has no {side}grand totals."
        )

    _store_workbook(params.filepath, tree)
    states = ", ".join(f"{side}s {'on' if on else 'off'}" for _, side, on in given)
    return _reply(f"Grand totals on '{params.worksheet_name}': {states}.")
