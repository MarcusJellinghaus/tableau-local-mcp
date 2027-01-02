"""MCP tools for worksheet tooltips."""

from typing import Any

from lxml import etree
from mcp.types import ToolAnnotations
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import ConfigDict, Field

from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.dashboard_xml import _check_font
from tableau_local_mcp.describe.sheets import _read_tooltip, _Tooltip
from tableau_local_mcp.field_lookup import _check_sheet_fields, _resolve_field_full
from tableau_local_mcp.field_refs import _split_field_input
from tableau_local_mcp.formula_fields import (
    _has_physical_fields,
    _known_fields,
    _match,
)
from tableau_local_mcp.formula_text import (
    _chain_names,
    _escape_name,
    _is_name_chain,
    _qualifier_readings,
)
from tableau_local_mcp.models_common import ToolInput, WorkbookPath
from tableau_local_mcp.replies import _FIELD_NAMES_HINT, _reply
from tableau_local_mcp.reply_stop import _fit, _fit_groups
from tableau_local_mcp.tooltip_refs import _tooltip_placeholder
from tableau_local_mcp.workbook_io import (
    _parse_workbook,
    _parse_workbook_for_edit,
    _store_workbook,
)
from tableau_local_mcp.worksheet_xml import _PANE_ORDER, _first_pane
from tableau_local_mcp.xml_helpers import _ds_label, _find_ws_datasource
from tableau_local_mcp.xml_order import _insert_in_order


class ModifyTooltipInput(ToolInput):
    """Input for setting a worksheet tooltip."""

    model_config = ConfigDict(str_strip_whitespace=True)
    file_path: WorkbookPath
    worksheet_name: str = Field(
        ..., description="Name of the worksheet to set tooltip for", min_length=1
    )
    tooltip_lines: list[dict[Any, Any]] = Field(
        ...,
        description=(
            "List of tooltip line objects. Each line is a dict with 'segments' (list of text segments). "
            "Each segment is a dict with 'text' (string) and optional formatting: "
            "'bold' (bool), 'fontcolor' ('#RRGGBB'), 'fontname' (string), "
            "'fontsize' (whole number of points, such as '9'). "
            "Use field references like '<[datasource].[field]>' or simple '<FieldName>' which will be auto-resolved. "
            "Example: [{'segments': [{'text': 'Sales: ', 'bold': true, 'fontcolor': '#787878'}, {'text': '<[Sales]>', 'fontname': 'Tableau Bold'}]}]"
        ),
    )


def _chosen_placeholder(table: etree._Element, info: dict[str, Any]) -> str | None:
    """Choose the reference on Tooltip a placeholder of a field uses.

    A reference typed with a number after its suffix keeps its form.

    Returns:
        The reference of ``_tooltip_placeholder``, or None to keep the resolved one.
    """
    return None if info["number"] else _tooltip_placeholder(table, info)


def _resolve_field_ref(
    simple_name: str,
    root: etree._Element,
    own: etree._Element | None,
    notes: list[str],
    table: etree._Element,
) -> str:
    """Resolve a field reference like '<FieldName>' to a fully-qualified Tableau reference.

    A reference without a datasource is searched with ``_resolve_field_full`` in
    ``own``, the sheet's datasource, first, then in every other top-level datasource
    except Parameters in document order: columns with a role first, then the raw
    connection columns, captions before internal names, never the copies of other
    datasources' fields. A name no datasource has is returned unchanged, as it may be
    a Tableau placeholder.

    A reference that names its datasource, ``<[Sales].[sum:Amount:qk]>``, is checked
    against that datasource and written with its internal name. A field of that
    datasource is written as the short form writes it: by its internal name, with the
    given prefixes, suffix and number, or the field's own ones when none are given. Any
    other field part stays as given, without a prefix check, so sets and
    ``<local-name>`` fields pass; it must be a known field of the datasource, unless the
    datasource lists no physical field (a published one, say). A Parameters reference
    keeps its field part as written. ``notes`` gets the notes of
    ``_check_sheet_fields`` on a field found.

    A dimension that resolves to ``none:`` takes the field's aggregated reference on
    the Tooltip shelf of ``table``, the sheet's table, as ``_tooltip_placeholder``
    chooses it: Tableau draws nothing for ``none:`` on Tooltip.

    Qualifier key:
      none = no aggregation (dimension)
      sum  = SUM aggregation (numeric measure, row-level calculations included)
      ctd  = COUNTD aggregation (any other measure)
      usr  = user aggregation (aggregated calculation, taken as it is)
      nk   = nominal key, ok = ordinal key, qk = quantitative key

    Returns:
        The fully-qualified form with proper qualifiers like:
          '<[datasource].[none:FIELD:nk]>'  for dimensions (nominal)
          '<[datasource].[none:FIELD:ok]>'  for dimensions (ordinal)
          '<[datasource].[sum:FIELD:qk]>'   for numeric measures
          '<[datasource].[usr:FIELD:qk]>'   for aggregated calculations
        or ``simple_name`` unchanged when no datasource has the field.

    Raises:
        ToolFailure: If the reference names an unknown datasource, or a field the
            datasource it names doesn't have.
    """
    inner = simple_name[1:-1].strip()
    named, part = (
        _split_field_input(root, inner, own) if own is not None else (None, inner)
    )
    if named is None:
        others = [
            ds
            for ds in root.findall("datasources/datasource")
            if ds.get("name", "") != "Parameters" and ds is not own
        ]
        for ds in ([own] if own is not None else []) + others:
            info = _resolve_field_full(inner, ds, ds.get("name", ""))
            if info:
                notes.extend(_check_sheet_fields([info]))
                chosen = _chosen_placeholder(table, info)
                return f"<{chosen or info['qualified_ref']}>"
        return simple_name

    ds_name = named.get("name", "")
    is_params = ds_name == "Parameters"
    info = _resolve_field_full(part, named, ds_name)
    # A Parameters field keeps its text: its qualified_ref would add a derivation.
    if info is not None and not is_params:
        notes.extend(_check_sheet_fields([info]))
        chosen = _chosen_placeholder(table, info)
        if chosen is not None:
            return f"<{chosen}>"
        ref = str(info["qualified_ref"])
        return f"<{ref[:-1]}{info['number']}]>"
    if is_params or _has_physical_fields(named):
        chained = _is_name_chain(part) and len(_chain_names(part)) > 1
        candidates = [part] + [
            q.name if chained else _escape_name(q.name)
            for q in _qualifier_readings(part)
        ]
        fields = _known_fields(named)
        if not any(_match(fields, c) for c in candidates):
            hint = (
                "list_parameters shows the names." if is_params else _FIELD_NAMES_HINT
            )
            raise ToolFailure(
                f"Unknown field {part} in datasource '{_ds_label(named)}'. {hint}"
            )
    return f"<{_escape_name(ds_name)}.{part}>"


def _build_tooltip_xml(
    tooltip_lines: list[dict[Any, Any]],
    root: etree._Element,
    own: etree._Element | None,
    notes: list[str],
    table: etree._Element,
) -> etree._Element:
    """Build a <customized-tooltip> element from structured tooltip_lines.

    ``notes`` gets the notes of the field references, as ``_resolve_field_ref`` adds
    them; ``table`` is the sheet's table, whose Tooltip shelf the references use.

    Each line in tooltip_lines contains 'segments' — a list of dicts with:
        text: str — The display text or field reference
        bold: bool — Whether text is bold (maps to <run bold="true">)
        fontcolor: str — Hex color like '#787878'
        fontname: str — Font name like 'Tableau Bold'
        fontsize: str — Font size like '9'

    The fonts of all segments are checked with ``_check_font`` before anything is
    built; a fontsize that is not a whole number or a fontcolor that is not #RRGGBB
    raises its ToolFailure.

    Returns:
        The new `<customized-tooltip>` element, not yet attached to a worksheet.
    """
    for line in tooltip_lines:
        for seg in line.get("segments", []):
            fontsize = seg.get("fontsize")
            _check_font(
                str(fontsize) if fontsize is not None else None,
                seg.get("fontcolor") or None,
            )

    nsmap = {"user": "http://www.tableausoftware.com/xml/user"}
    ct = etree.Element("customized-tooltip", nsmap=nsmap)
    ft = etree.SubElement(ct, "formatted-text")

    for line_idx, line in enumerate(tooltip_lines):
        segments = line.get("segments", [])
        for seg in segments:
            run = etree.SubElement(ft, "run")
            text = seg.get("text", "")

            # Resolve simple field references like <FieldName>
            # Check if text contains field references in < > brackets
            import re as _re

            parts = _re.split(r"(<[^>]+>)", text)
            resolved_parts = []
            for part in parts:
                if part.startswith("<") and part.endswith(">"):
                    resolved_parts.append(
                        _resolve_field_ref(part, root, own, notes, table)
                    )
                else:
                    resolved_parts.append(part)
            run.text = "".join(resolved_parts)

            # Set formatting attributes
            if seg.get("bold"):
                run.set("bold", "true")
            if seg.get("fontcolor"):
                run.set("fontcolor", seg["fontcolor"])
            if seg.get("fontname"):
                run.set("fontname", seg["fontname"])
            if seg.get("fontsize"):
                run.set("fontsize", str(seg["fontsize"]))

        # Add line break between lines (not after last line)
        if line_idx < len(tooltip_lines) - 1:
            br_run = etree.SubElement(ft, "run")
            br_run.text = "\n"

    return ct


@mcp.tool(
    annotations=tool_labels(
        read_only=False,
        destructive=False,
        idempotent=True,
        title="Set Worksheet Tooltip",
    ),
)
async def modify_tooltip(params: ModifyTooltipInput) -> str:
    """Set or replace a customized tooltip on a worksheet.

    Tableau tooltips use <run> elements with formatting attributes (bold, fontcolor,
    fontname, fontsize) — NOT HTML tags like <b> or <i>. This tool generates the
    correct XML structure.

    Field references can be simple ('<FieldName>') which will be auto-resolved
    to fully-qualified form, or already fully-qualified ('<[datasource].[field]>').

    An existing tooltip is replaced in the pane that holds it; otherwise the tooltip
    goes into the worksheet's first pane (created when the worksheet has none). A
    fontcolor other than '#RRGGBB' or a fontsize other than a whole number of points
    is an error and changes nothing.

    Example tooltip_lines:
    [
        {"segments": [
            {"text": "Region: ", "bold": true, "fontcolor": "#787878", "fontsize": "9"},
            {"text": "<Region>", "fontname": "Tableau Bold", "fontsize": "9"}
        ]},
        {"segments": [
            {"text": "Sales: ", "fontcolor": "#787878", "fontsize": "9"},
            {"text": "<Sales>", "bold": true, "fontsize": "9"}
        ]}
    ]

    Args:
        params: Contains file_path, worksheet_name, and tooltip_lines.

    Returns:
        str: One line: whether the tooltip was added or replaced, and the worksheet.

    Raises:
        ToolFailure: If tooltip_lines has no segments, or the worksheet is not found
            or has no table; the message says why.
    """
    # Such lines would replace the sheet's tooltip with an empty one
    if not any(line.get("segments") for line in params.tooltip_lines):
        raise ToolFailure(
            "tooltip_lines has no segments. Give at least one line with a segment."
        )
    tree = _parse_workbook_for_edit(params.file_path)
    root = tree.getroot()

    # Find the worksheet
    ws = None
    for w in root.findall(".//worksheet"):
        if w.get("name", "") == params.worksheet_name:
            ws = w
            break

    if ws is None:
        available = [w.get("name", "?") for w in root.findall(".//worksheet")]
        raise ToolFailure(
            f"Worksheet '{params.worksheet_name}' not found.\n\n"
            f"Available worksheets: {', '.join(available)}"
        )

    table = ws.find("table")
    if table is None:
        raise ToolFailure(f"Worksheet '{params.worksheet_name}' has no table element.")

    # Field references search the sheet's own datasource first; without any
    # datasource besides Parameters the workbook-order search is all there is.
    has_datasource = any(
        ds.get("name", "") != "Parameters"
        for ds in root.findall("./datasources/datasource")
    )
    own = _find_ws_datasource(root, ws)[0] if has_datasource else None
    notes: list[str] = []
    new_tooltip = _build_tooltip_xml(params.tooltip_lines, root, own, notes, table)

    # An existing tooltip is replaced where it stands, in whichever pane; a new one
    # goes into the first pane, at its place in the pane's child order.
    slot = table.find("panes/pane/customized-tooltip")
    if slot is not None:
        verb = "Replaced"
    else:
        slot = _insert_in_order(_first_pane(table), "customized-tooltip", _PANE_ORDER)
        verb = "Added"
    slot.addnext(new_tooltip)
    pane = slot.getparent()
    if pane is not None:
        pane.remove(slot)

    _store_workbook(params.file_path, tree)
    # A field used twice gives its note twice
    return _reply(
        f"{verb} tooltip on '{params.worksheet_name}'.", *dict.fromkeys(notes)
    )


class ListTooltipsInput(ToolInput):
    """Input for listing all tooltips in a workbook."""

    model_config = ConfigDict(str_strip_whitespace=True)
    file_path: WorkbookPath
    worksheet_name: str | None = Field(
        default=None,
        description="Optional: show tooltip for a specific worksheet only.",
    )


def _tooltip_details(name: str, tip: _Tooltip) -> str:
    """Write the details of one sheet's tooltip.

    Returns:
        ``<name>: <kind> tooltip``, for a custom one followed by its text, or
        ``(empty)``, and its Viz in Tooltip sheets; ``<name>: no view`` for a
        sheet without a view.
    """
    if tip.kind == "no view":
        return f"{name}: no view"
    lines = [f"{name}: {tip.kind} tooltip"]
    if tip.kind == "custom":
        lines.append(tip.text or "(empty)")
        if tip.viz:
            lines.append(f"Viz in Tooltip: {', '.join(tip.viz)}")
    return "\n".join(lines)


@mcp.tool(
    annotations=ToolAnnotations(
        title="List All Worksheet Tooltips",
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def list_tooltips(params: ListTooltipsInput) -> str:
    """Tell which worksheets have a custom tooltip; show one sheet's tooltip.

    Without worksheet_name: how many sheets use the default tooltip, and the
    names of those with a custom tooltip or no view. With worksheet_name
    (case-insensitive): its tooltip text and Viz in Tooltip sheets. Copies in
    a story are not counted.

    Args:
        params: Contains file_path and optional worksheet_name.

    Returns:
        str: The tooltip summary, or the tooltip of the named worksheet.

    Raises:
        ToolFailure: If the named worksheet is not found; the message lists the
            worksheets.
    """
    root = _parse_workbook(params.file_path).getroot()
    worksheets = root.findall("./worksheets/worksheet")
    tips = [(ws.get("name", "unnamed"), _read_tooltip(ws)) for ws in worksheets]

    if params.worksheet_name:
        wanted = params.worksheet_name.lower()
        matched = [(name, tip) for name, tip in tips if name.lower() == wanted]
        if not matched:
            available = [ws.get("name", "?") for ws in worksheets]
            raise ToolFailure(
                f"Worksheet '{params.worksheet_name}' not found. "
                f"Available: {', '.join(available)}"
            )
        # No hint: worksheet_name is already given, nothing narrows the reply further.
        return _fit([_tooltip_details(name, tip) for name, tip in matched], sep="\n\n")

    custom = [name for name, tip in tips if tip.kind == "custom"]
    no_view = [name for name, tip in tips if tip.kind == "no view"]
    total = len(tips)
    if not custom and not no_view:
        return f"{total} worksheets, all with the default tooltip"
    groups = [
        (label, names)
        for label, names in (("custom tooltip", custom), ("no view", no_view))
        if names
    ]
    default = total - len(custom) - len(no_view)
    return _fit_groups(
        groups,
        head=f"{total} worksheets, {default} with the default tooltip",
        hint="worksheet_name",
    )
