"""MCP tools for worksheet tooltips."""

from dataclasses import dataclass
from typing import Any

from lxml import etree
from mcp.types import ToolAnnotations
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel, ConfigDict, Field

from tableau_local_mcp.app import mcp
from tableau_local_mcp.dashboard_xml import _check_font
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
from tableau_local_mcp.models_common import WorkbookPath
from tableau_local_mcp.replies import _reply
from tableau_local_mcp.reply_stop import _fit, _fit_groups
from tableau_local_mcp.workbook_io import (
    _parse_workbook,
    _parse_workbook_for_edit,
    _store_workbook,
)
from tableau_local_mcp.worksheet_xml import _PANE_ORDER, _first_pane
from tableau_local_mcp.xml_helpers import (
    _ds_label,
    _find_ws_datasource,
    _resolve_field_full,
)
from tableau_local_mcp.xml_order import _insert_in_order


class SetTooltipInput(BaseModel):
    """Input for setting a worksheet tooltip."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: WorkbookPath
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


def _resolve_field_ref(
    simple_name: str, root: etree._Element, own: etree._Element | None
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
    keeps its field part as written.

    Qualifier key:
      none = no aggregation (dimension)
      sum  = SUM aggregation (native measure)
      usr  = user calculation (calculated field)
      nk   = nominal key, ok = ordinal key, qk = quantitative key

    Returns:
        The fully-qualified form with proper qualifiers like:
          '<[datasource].[none:FIELD:nk]>'  for dimensions (nominal)
          '<[datasource].[none:FIELD:ok]>'  for dimensions (ordinal)
          '<[datasource].[sum:FIELD:qk]>'   for measures
          '<[datasource].[usr:FIELD:qk]>'   for calculated measures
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
                return f"<{info['qualified_ref']}>"
        return simple_name

    ds_name = named.get("name", "")
    is_params = ds_name == "Parameters"
    info = _resolve_field_full(part, named, ds_name)
    # A Parameters field keeps its text: its qualified_ref would add a derivation.
    if info is not None and not is_params:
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
            raise ToolFailure(
                f"Unknown field {part} in datasource '{_ds_label(named)}'."
            )
    return f"<{_escape_name(ds_name)}.{part}>"


def _build_tooltip_xml(
    tooltip_lines: list[dict[Any, Any]],
    root: etree._Element,
    own: etree._Element | None,
) -> etree._Element:
    """Build a <customized-tooltip> element from structured tooltip_lines.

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
                    resolved_parts.append(_resolve_field_ref(part, root, own))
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
    name="tableau_set_tooltip",
    annotations=ToolAnnotations(
        title="Set Worksheet Tooltip",
        readOnlyHint=False,
        destructiveHint=False,
        idempotentHint=False,
        openWorldHint=False,
    ),
)
async def tableau_set_tooltip(params: SetTooltipInput) -> str:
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
        params: Contains filepath, worksheet_name, and tooltip_lines.

    Returns:
        str: One line: whether the tooltip was added or replaced, and the worksheet.

    Raises:
        ToolFailure: If the worksheet is not found or has no table; the message
            says why.
    """
    tree = _parse_workbook_for_edit(params.filepath)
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
    new_tooltip = _build_tooltip_xml(params.tooltip_lines, root, own)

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

    _store_workbook(params.filepath, tree)
    return _reply(f"{verb} tooltip on '{params.worksheet_name}'.")


class ListTooltipsInput(BaseModel):
    """Input for listing all tooltips in a workbook."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: WorkbookPath
    worksheet_name: str | None = Field(
        default=None,
        description="Optional: show tooltip for a specific worksheet only.",
    )


def _extract_tooltip_text(elem: etree._Element) -> str:
    """Recursively extract text from a formatted-text or run element.

    Returns:
        The text of `elem` and all its descendants, tails included.
    """
    parts = []
    if elem.text:
        parts.append(elem.text)
    for child in elem:
        parts.append(_extract_tooltip_text(child))
        if child.tail:
            parts.append(child.tail)
    return "".join(parts)


@dataclass(frozen=True)
class _Tooltip:
    """What a worksheet's tooltip is, read from its XML."""

    kind: str  # "custom", "default" or "no view"
    text: str  # the tooltip text, "" unless custom
    viz: list[str]  # the sheets embedded through Viz in Tooltip


def _formatted_tooltip(formatted: etree._Element | None) -> _Tooltip:
    """Read a custom tooltip from its formatted text, which may be missing.

    Returns:
        A custom tooltip with its stripped text and its Viz in Tooltip sheets.
    """
    if formatted is None:
        return _Tooltip("custom", "", [])
    viz = [
        run.get("vizref", "") for run in formatted.iter("run") if run.get("vizref", "")
    ]
    return _Tooltip("custom", _extract_tooltip_text(formatted).strip(), viz)


def _read_tooltip(ws: etree._Element) -> _Tooltip:
    """Read a worksheet's tooltip.

    A ``<customized-tooltip>`` is custom, even when empty. Without one, the first
    ``<tooltip>`` encoding with formatted text is custom when that text is not
    empty. A sheet with a table and neither has the default tooltip; a sheet
    without a table has no view.

    Returns:
        The tooltip of the sheet.
    """
    custom = ws.find(".//customized-tooltip")
    if custom is not None:
        return _formatted_tooltip(custom.find("formatted-text"))
    for enc in ws.iter("tooltip"):
        formatted = enc.find("formatted-text")
        if formatted is not None:
            if _extract_tooltip_text(formatted).strip():
                return _formatted_tooltip(formatted)
            break
    if ws.find(".//table") is None:
        return _Tooltip("no view", "", [])
    return _Tooltip("default", "", [])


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
    name="tableau_list_tooltips",
    annotations=ToolAnnotations(
        title="List All Worksheet Tooltips",
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def tableau_list_tooltips(params: ListTooltipsInput) -> str:
    """Tell which worksheets have a custom tooltip; show one sheet's tooltip.

    Without worksheet_name: how many sheets use the default tooltip, and the
    names of those with a custom tooltip or no view. With worksheet_name
    (case-insensitive): its tooltip text and Viz in Tooltip sheets. Copies in
    a story are not counted.

    Args:
        params: Contains filepath and optional worksheet_name.

    Returns:
        str: The tooltip summary, or the tooltip of the named worksheet.

    Raises:
        ToolFailure: If the named worksheet is not found; the message lists the
            worksheets.
    """
    root = _parse_workbook(params.filepath).getroot()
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
