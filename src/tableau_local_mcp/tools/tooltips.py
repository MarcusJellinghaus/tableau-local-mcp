"""MCP tools for worksheet tooltips."""

import os
from typing import Any

from lxml import etree
from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field, field_validator

from tableau_local_mcp.app import mcp
from tableau_local_mcp.dashboard_xml import _check_font
from tableau_local_mcp.workbook_io import (
    _parse_workbook,
    _parse_workbook_for_edit,
    _store_workbook,
)
from tableau_local_mcp.worksheet_xml import _PANE_ORDER, _first_pane
from tableau_local_mcp.xml_helpers import _insert_in_order


class SetTooltipInput(BaseModel):
    """Input for setting a worksheet tooltip."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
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

    @field_validator("filepath")
    @classmethod
    def validate_filepath(cls, v: str) -> str:
        """Check that the path names a .twb or .twbx file.

        Returns:
            The unchanged path.

        Raises:
            ValueError: If the path has another extension.
        """
        if not v.endswith((".twb", ".twbx")):
            raise ValueError("File must be a .twb or .twbx file")
        return v


def _resolve_field_ref(simple_name: str, root: etree._Element) -> str:
    """Resolve a simple field name like '<FieldName>' to fully-qualified Tableau reference.

    Searches datasource columns for matching captions or internal names.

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
    """
    # Already fully qualified with qualifier?
    if simple_name.startswith("<[") and "].[" in simple_name:
        return simple_name

    # Strip < > for matching
    clean = simple_name.strip("<>").strip()
    if not clean:
        return simple_name

    # Search all datasources for a matching field
    # Priority: caption match first, then internal name match
    for ds in root.findall(".//datasource"):
        ds_name = ds.get("name", "")
        if ds_name == "Parameters":
            continue
        # Pass 1: exact caption match (display name)
        for col in ds.findall(".//column"):
            caption = col.get("caption", "")
            if caption.lower() == clean.lower():
                name = col.get("name", "")
                internal = name.strip("[]")
                role = col.get("role", "dimension")
                col_type = col.get("type", "nominal")
                has_calc = col.find(".//calculation") is not None
                if role == "measure":
                    prefix = "usr" if has_calc else "sum"
                    suffix = "qk"
                else:
                    prefix = "none"
                    suffix = "ok" if col_type == "ordinal" else "nk"
                return f"<[{ds_name}].[{prefix}:{internal}:{suffix}]>"
        # Pass 2: internal name match (fallback)
        for col in ds.findall(".//column"):
            name = col.get("name", "")
            internal = name.strip("[]")
            if internal.lower() == clean.lower():
                role = col.get("role", "dimension")
                col_type = col.get("type", "nominal")
                has_calc = col.find(".//calculation") is not None
                if role == "measure":
                    prefix = "usr" if has_calc else "sum"
                    suffix = "qk"
                else:
                    prefix = "none"
                    suffix = "ok" if col_type == "ordinal" else "nk"
                return f"<[{ds_name}].[{prefix}:{internal}:{suffix}]>"

    # No match found — return as-is
    return simple_name


def _build_tooltip_xml(
    tooltip_lines: list[dict[Any, Any]], root: etree._Element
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
    raises its ValueError.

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
                    resolved_parts.append(_resolve_field_ref(part, root))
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

    Call tableau_save_workbook afterwards to persist.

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
        str: Confirmation message with tooltip details.
    """
    try:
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
            return (
                f"Worksheet '{params.worksheet_name}' not found.\n\n"
                f"Available worksheets: {', '.join(available)}"
            )

        table = ws.find("table")
        if table is None:
            return f"Error: Worksheet '{params.worksheet_name}' has no table element."

        try:
            new_tooltip = _build_tooltip_xml(params.tooltip_lines, root)
        except ValueError as e:
            return f"Error: {e}"

        # An existing tooltip is replaced where it stands, in whichever pane; a new one
        # goes into the first pane, at its place in the pane's child order.
        slot = table.find("panes/pane/customized-tooltip")
        if slot is not None:
            action = "Replaced existing"
        else:
            slot = _insert_in_order(
                _first_pane(table), "customized-tooltip", _PANE_ORDER
            )
            action = "Added new"
        slot.addnext(new_tooltip)
        pane = slot.getparent()
        if pane is not None:
            pane.remove(slot)

        # Count segments for summary
        total_segments = sum(
            len(line.get("segments", [])) for line in params.tooltip_lines
        )
        total_lines = len(params.tooltip_lines)

        # Cache the modified tree
        _store_workbook(params.filepath, tree)
        return (
            f"✅ {action} tooltip on worksheet **{params.worksheet_name}**.\n\n"
            f"**{total_lines} lines** with **{total_segments} text segments** total.\n\n"
            f"**Formatting features used:** "
            f"{'bold, ' if any(s.get('bold') for line in params.tooltip_lines for s in line.get('segments', [])) else ''}"
            f"{'fontcolor, ' if any(s.get('fontcolor') for line in params.tooltip_lines for s in line.get('segments', [])) else ''}"
            f"{'fontname, ' if any(s.get('fontname') for line in params.tooltip_lines for s in line.get('segments', [])) else ''}"
            f"{'fontsize' if any(s.get('fontsize') for line in params.tooltip_lines for s in line.get('segments', [])) else ''}"
            f"\n\n**Important:** Call `tableau_save_workbook` to persist this change."
        )

    except Exception as e:
        return f"Error setting tooltip: {type(e).__name__}: {e}"


class ListTooltipsInput(BaseModel):
    """Input for listing all tooltips in a workbook."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    worksheet_name: str | None = Field(
        default=None,
        description="Optional: show tooltip for a specific worksheet only.",
    )

    @field_validator("filepath")
    @classmethod
    def validate_filepath(cls, v: str) -> str:
        """Check that the path names a .twb or .twbx file.

        Returns:
            The unchanged path.

        Raises:
            ValueError: If the path has another extension.
        """
        if not v.endswith((".twb", ".twbx")):
            raise ValueError("File must be a .twb or .twbx file")
        return v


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
    """Extract and display tooltip configurations for all worksheets.

    Shows the tooltip text content for each worksheet, including field
    references (e.g., <[Sales]>), HTML formatting, and whether the tooltip
    is customized or uses Tableau's default (automatic) tooltip.

    Also detects Viz in Tooltip configurations where a worksheet is
    embedded inside another worksheet's tooltip.

    Args:
        params: Contains filepath and optional worksheet_name.

    Returns:
        str: Markdown-formatted list of all tooltips.
    """
    try:
        tree = _parse_workbook(params.filepath)
        root = tree.getroot()
        lines = [f"# Tooltips in `{os.path.basename(params.filepath)}`\n"]

        worksheets = root.findall(".//worksheet")
        if params.worksheet_name:
            worksheets = [
                ws
                for ws in worksheets
                if ws.get("name", "").lower() == params.worksheet_name.lower()
            ]
            if not worksheets:
                available = [ws.get("name", "?") for ws in root.findall(".//worksheet")]
                return f"Worksheet '{params.worksheet_name}' not found. Available: {', '.join(available)}"

        for ws in worksheets:
            ws_name = ws.get("name", "unnamed")
            lines.append(f"## {ws_name}\n")

            # Look for customized-tooltip in multiple locations
            tooltip_found = False

            # Path 1: <table><pane><customized-tooltip>
            for ct in ws.findall(".//customized-tooltip"):
                tooltip_found = True
                formatted = ct.find("formatted-text")
                if formatted is not None:
                    text = _extract_tooltip_text(formatted)
                    if text.strip():
                        lines.append(
                            f"**Customized tooltip:**\n```\n{text.strip()}\n```\n"
                        )
                    else:
                        lines.append("**Customized tooltip:** _(empty)_\n")

                    # Check for Viz in Tooltip references
                    for run in formatted.findall(".//run"):
                        viz_ref = run.get("vizref", "")
                        if viz_ref:
                            lines.append(
                                f"**Viz in Tooltip:** Embeds worksheet `{viz_ref}`\n"
                            )
                else:
                    lines.append("**Customized tooltip:** _(no formatted text)_\n")
                break  # Only first customized-tooltip per worksheet

            # Path 2: Check tooltip encoding attributes
            if not tooltip_found:
                for enc in ws.findall(".//tooltip"):
                    formatted = enc.find("formatted-text")
                    if formatted is not None:
                        text = _extract_tooltip_text(formatted)
                        if text.strip():
                            tooltip_found = True
                            lines.append(
                                f"**Tooltip encoding:**\n```\n{text.strip()}\n```\n"
                            )
                        break

            # Path 3: Check for tooltip style attributes
            if not tooltip_found:
                table = ws.find(".//table")
                if table is not None:
                    # Check if tooltip is responsive/auto
                    tooltip_style = None
                    for style in ws.findall(".//style-rule"):
                        element = style.get("element", "")
                        if "tooltip" in element.lower():
                            tooltip_style = element
                            break

                    if tooltip_style:
                        lines.append(
                            f"**Tooltip style:** `{tooltip_style}` (default/automatic)\n"
                        )
                    else:
                        lines.append(
                            "**Default tooltip** _(automatic — Tableau generates from visible fields)_\n"
                        )
                else:
                    lines.append("**No table/view** _(tooltip not applicable)_\n")

        return "\n".join(lines)

    except Exception as e:
        return f"Error listing tooltips: {type(e).__name__}: {e}"
