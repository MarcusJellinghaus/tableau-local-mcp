"""MCP tool that analyses the visual configuration of worksheets and dashboards."""

import os
from typing import Any

from lxml import etree
from mcp.types import ToolAnnotations
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel, ConfigDict, Field

from tableau_local_mcp.action_describe import _describe_action
from tableau_local_mcp.action_xml import _workbook_actions
from tableau_local_mcp.app import mcp
from tableau_local_mcp.dashboard_layout_xml import (
    _format_dashboard_overview,
    _format_zone_block,
    _read_dashboard,
)
from tableau_local_mcp.field_reading import _instance_columns
from tableau_local_mcp.field_uses import _MULTIPLE_VALUES
from tableau_local_mcp.models_common import WorkbookPath
from tableau_local_mcp.workbook_io import _parse_workbook
from tableau_local_mcp.worksheet_view import _analyze_worksheet


def _match(elems: list[etree._Element], name: str) -> list[etree._Element]:
    """Elements named name: exact matches if any, else stripped case-insensitive ones.

    Returns:
        The matching elements in document order; empty when none matches.
    """
    exact = [e for e in elems if e.get("name") == name]
    return exact or [
        e for e in elems if e.get("name", "").strip().lower() == name.lower()
    ]


def _analyze_actions(root: etree._Element) -> list[dict[str, Any]]:
    """Extract the workbook's actions.

    Covers filter, highlight, URL, go-to-sheet, parameter and set actions of the
    workbook, not those of a datasource.

    Returns:
        One dict per action.
    """
    actions = []
    for action in _workbook_actions(root):
        a_info = _describe_action(root, action)
        a_info["name"] = a_info["name"] or "unnamed"
        actions.append(a_info)
    return actions


def _shown(text: str, measures: list[str]) -> str:
    """Quote a shelf or encoding entry; one holding Measure Values names its measures.

    Returns:
        ``text`` in backticks, followed by ``(SUM(Amount), row count)`` when it holds
        ``[Multiple Values]`` and the sheet shows measures through it.
    """
    shown = f"`{text}`"
    if measures and _MULTIPLE_VALUES in text:
        shown += f" ({', '.join(measures)})"
    return shown


def _format_visual_analysis(analysis: dict[str, Any]) -> str:
    """Format the visual analysis dict into readable Markdown.

    Returns:
        The Markdown report.
    """
    lines = [f"# Visual Analysis: `{os.path.basename(analysis.get('filepath', ''))}`\n"]

    worksheets = analysis.get("worksheets", [])
    if "worksheets" in analysis:
        lines.append(f"## Worksheets ({len(worksheets)})\n")
    for ws in worksheets:
        lines.append(f"### 📊 {ws['name']}\n")

        if ws.get("datasources"):
            lines.append(f"**Datasources:** {', '.join(ws['datasources'])}")

        if ws.get("note"):
            lines.append(f"_Note: {ws['note']}_\n")
            continue

        measures = ws.get("measure_values", [])
        if ws.get("rows_shelf"):
            lines.append(f"**Rows:** {_shown(ws['rows_shelf'], measures)}")
        if ws.get("cols_shelf"):
            lines.append(f"**Columns:** {_shown(ws['cols_shelf'], measures)}")
        if ws.get("pages_shelf"):
            lines.append(f"**Pages:** `{ws['pages_shelf']}`")

        if ws.get("title"):
            lines.append(f"**Title:** `{ws['title']}`")

        if ws.get("dual_axis"):
            lines.append("**Dual Axis Detected**")
        elif ws.get("multiple_panes"):
            lines.append("**Multiple panes (separate axes)**")

        if ws.get("totals"):
            lines.append(f"**Totals:** {', '.join(ws['totals'])}")

        if ws.get("measure_names_active"):
            lines.append("**Filter [Measure Names]**: Active")

        marks = ws.get("mark_type", ["automatic"])
        lines.append(f"**Mark Type:** {', '.join(marks)}")

        encodings = ws.get("encodings", {})
        if encodings:
            lines.append("\n**Encodings:**")
            for enc_name, fields in encodings.items():
                if isinstance(fields, list) and fields and isinstance(fields[0], dict):
                    # Color Palettes mapping
                    palette_map = [
                        f"`{k}` -> {v}" for item in fields for k, v in item.items()
                    ]
                    lines.append(f"- **{enc_name}:** {', '.join(palette_map)}")
                elif isinstance(fields, list):
                    shown = ", ".join(_shown(f, measures) for f in fields)
                    lines.append(f"- **{enc_name}:** {shown}")

        ref_lines = ws.get("reference_lines", [])
        if ref_lines:
            lines.append("\n**Reference Lines:**")
            for rl in ref_lines:
                lines.append(f"- {rl}")

        ws_format = ws.get("worksheet_formatting", [])
        if ws_format:
            lines.append("\n**Worksheet Formatting:**")
            for wf in ws_format:
                lines.append(f"- {wf}")

        filters = ws.get("filters", [])
        if filters:
            lines.append(f"\n**Filters ({len(filters)}):**")
            for f in filters:
                desc = f"- `{f['column']}` (class: {f['class']})"
                if f.get("members"):
                    desc += f" → values: {', '.join(f['members'][:5])}"
                    if len(f.get("members", [])) > 5:
                        desc += "..."
                elif f.get("member"):
                    desc += f" → {f['member']}"
                lines.append(desc)

        sorts = ws.get("sorts", [])
        if sorts:
            lines.append("\n**Sorts:**")
            for s in sorts:
                desc = f"- `{s['column']}` {s['direction']}"
                if s.get("using"):
                    desc += f" (by: {s['using']})"
                lines.append(desc)

        lines.append("")

    # Dashboards: zone blocks or overview lines, already formatted
    if "dashboards" in analysis:
        dashboards = analysis["dashboards"]
        lines.append(f"## Dashboards ({len(dashboards)})\n")
        # Overview lines go one per line; zone blocks are set apart by a blank line
        lines.append(("\n" if analysis.get("overview") else "\n\n").join(dashboards))
        lines.append("")
        if analysis.get("overview"):
            lines.append(
                "Call again with dashboard_name to list a dashboard's zones"
                " with ids and positions.\n"
            )

    # Actions
    actions = analysis.get("actions", [])
    if actions:
        lines.append(f"## Actions ({len(actions)})\n")
        for a in actions:
            lines.append(f"- **{a['name']}** (type: {a.get('type') or '?'})")
            if a.get("activation"):
                lines.append(f"  - Activation: {a['activation']}")
            if a.get("sources"):
                lines.append(f"  - Sources: {', '.join(a['sources'])}")
            if a.get("targets"):
                lines.append(f"  - Targets: {', '.join(a['targets'])}")
            for label, value in a.get("details", []):
                lines.append(f"  - {label}: `{value}`")
            if a.get("url"):
                lines.append(f"  - URL: `{a['url']}`")
            if a.get("mappings"):
                pairs = ", ".join(f"`{src}` → `{tgt}`" for src, tgt in a["mappings"])
                lines.append(f"  - Field mappings: {pairs}")

    return "\n".join(lines)


class AnalyzeVisualsInput(BaseModel):
    """Input for analyzing visual configuration of worksheets and dashboards."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: WorkbookPath
    worksheet_name: str | None = Field(
        default=None,
        description=(
            "Show only this worksheet. If omitted, all worksheets,"
            " unless dashboard_name is given."
        ),
    )
    dashboard_name: str | None = Field(
        default=None,
        description=(
            "Show this dashboard's or story's zones with ids and positions."
            " If omitted, one line per dashboard, unless worksheet_name is given."
        ),
    )


@mcp.tool(
    name="tableau_analyze_visuals",
    annotations=ToolAnnotations(
        title="Analyze Worksheet & Dashboard Visual Configuration",
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def tableau_analyze_visuals(params: AnalyzeVisualsInput) -> str:
    """Analyze the visual configuration of worksheets and dashboards in a Tableau workbook.

    Without a name: the worksheets (shelves, marks, encodings, filters, sorts,
    datasources), one line per dashboard and the workbook's actions. With
    dashboard_name: that dashboard's zones as ``id kind name x,y w×h``; the ids
    work in tableau_set_dashboard_layout and tableau_modify_dashboard. With
    worksheet_name: only that worksheet. A name narrows the reply and drops the
    actions.

    This is a read-only analysis tool — it does not modify the workbook.

    Args:
        params: Contains filepath and optional worksheet_name/dashboard_name
            to filter the analysis to specific sheets.

    Returns:
        str: Markdown-formatted visual analysis of the workbook.

    Raises:
        ToolFailure: If the named worksheet or dashboard is missing; the message says
            why.
    """
    tree = _parse_workbook(params.filepath)
    root = tree.getroot()

    analysis: dict[str, Any] = {"filepath": params.filepath}
    ws_name, db_name = params.worksheet_name, params.dashboard_name

    # Direct children only: a story holds nested <worksheet> and <dashboard>
    worksheets = root.findall("./worksheets/worksheet")
    dashboards = root.findall("./dashboards/dashboard")
    sel_ws = _match(worksheets, ws_name) if ws_name else worksheets
    if ws_name and not sel_ws:
        available = ", ".join(ws.get("name", "?") for ws in worksheets)
        raise ToolFailure(f"Worksheet '{ws_name}' not found. Available: {available}")
    sel_db = _match(dashboards, db_name) if db_name else dashboards
    if db_name and not sel_db:
        available = ", ".join(db.get("name", "?") for db in dashboards)
        raise ToolFailure(f"Dashboard '{db_name}' not found. Available: {available}")

    instances = _instance_columns(root)
    if not ws_name and not db_name:
        analysis["worksheets"] = [_analyze_worksheet(ws, instances) for ws in sel_ws]
        if sel_db:
            analysis["dashboards"] = [
                _format_dashboard_overview(_read_dashboard(root, db)) for db in sel_db
            ]
            analysis["overview"] = True
        analysis["actions"] = _analyze_actions(root)
    else:
        if ws_name:
            analysis["worksheets"] = [
                _analyze_worksheet(ws, instances) for ws in sel_ws
            ]
        if db_name:
            analysis["dashboards"] = [
                _format_zone_block(_read_dashboard(root, db)) for db in sel_db
            ]

    return _format_visual_analysis(analysis)
