"""MCP tool that analyses the visual configuration of worksheets and dashboards."""

import os
from typing import Any

from lxml import etree
from mcp.types import ToolAnnotations
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel, ConfigDict, Field, field_validator

from tableau_local_mcp.action_describe import _describe_action
from tableau_local_mcp.action_xml import _workbook_actions
from tableau_local_mcp.app import mcp
from tableau_local_mcp.models_common import WorkbookPath
from tableau_local_mcp.workbook_io import _parse_workbook
from tableau_local_mcp.xml_order import _SORT_TAGS


def _analyze_worksheet(ws: etree._Element) -> dict[str, Any]:
    """Extract visual configuration from a single worksheet element.

    Returns:
        The worksheet's visual configuration.
    """
    info: dict[str, Any] = {"name": ws.get("name", "unnamed")}

    # --- Titles and Subtitles ---
    title_runs = ws.findall(".//layout-options/title/formatted-text/run")
    if title_runs:
        title_text = "".join(run.text for run in title_runs if run.text)
        if title_text.strip():
            info["title"] = title_text.strip()

    # --- Datasource dependencies ---
    deps = ws.findall(".//datasource-dependencies")
    info["datasources"] = [d.get("datasource", "?") for d in deps]

    # --- Table (shelves and panes) ---
    table = ws.find(".//table")
    if table is None:
        info["note"] = "No table/view element found (possibly a text or image sheet)"
        return info

    # --- Grand Totals / Subtotals ---
    totals = []
    if table.find(".//subtotals") is not None:
        totals.append("Subtotals")
    # Row totals are the Columns shelf's total attribute, column totals the Rows shelf's.
    for tag, kind in (("cols", "Row"), ("rows", "Column")):
        shelf = table.find(tag)
        if shelf is not None and shelf.get("total") == "true":
            totals.append(f"Grand Total ({kind})")
    if totals:
        info["totals"] = totals

    # Rows and Columns shelves
    rows_elem = table.find("rows")
    cols_elem = table.find("cols")
    info["rows_shelf"] = (
        rows_elem.text.strip() if rows_elem is not None and rows_elem.text else ""
    )
    info["cols_shelf"] = (
        cols_elem.text.strip() if cols_elem is not None and cols_elem.text else ""
    )

    # --- Mark type and Dual Axis ---
    panes = table.findall(".//pane")
    mark_types = set()
    for pane in panes:
        mark_elem = pane.find(".//mark")
        if mark_elem is not None:
            mark_types.add(mark_elem.get("class", "automatic"))
    # Also check style for mark class
    style_marks = table.findall(".//style-rule[@element='mark']")
    for sm in style_marks:
        mc = sm.find(".//mark")
        if mc is not None:
            mark_types.add(mc.get("class", "automatic"))
    info["mark_type"] = list(mark_types) if mark_types else ["automatic"]

    # A dual axis folds one measure's axis onto the other; panes alone are separate axes
    dual_axis = table.find(
        "style/style-rule[@element='axis']/encoding[@attr='space'][@fold='true']"
    )
    if dual_axis is not None:
        info["dual_axis"] = True
    elif len(panes) > 1:
        info["multiple_panes"] = True

    # --- Encodings (color, size, shape, label, detail, tooltip, path) ---
    encodings: dict[str, Any] = {}
    for enc_name in (
        "color",
        "size",
        "shape",
        "label",
        "detail",
        "tooltip",
        "path",
        "lod",
    ):
        enc_elems = table.findall(f".//{enc_name}")
        fields = []
        for enc in enc_elems:
            # Check direct column attribute
            col = enc.get("column")
            if col:
                fields.append(col)
            # Check nested encoding-field elements
            for ef in enc.findall(".//encoding-field"):
                fields.append(ef.get("column", ef.get("name", "?")))
            # For labels, check label-parts
            for lp in enc.findall(".//label-part"):
                lp_col = lp.get("column")
                if lp_col:
                    fields.append(lp_col)
        if fields:
            encodings[enc_name] = list(dict.fromkeys(fields))  # dedupe preserving order

    # Also scan pane encodings
    for pane in panes:
        for enc_node in pane.findall("encodings/*"):
            tag = enc_node.tag
            col = enc_node.get("column")
            if col:
                encodings.setdefault(tag, [])
                if col not in encodings[tag]:
                    encodings[tag].append(col)
                # Parse specific palette if available
                palette = enc_node.get("palette")
                if tag == "color" and palette:
                    encodings.setdefault("color_palettes", [])
                    encodings["color_palettes"].append({col: palette})
    # Palettes in the sheet's mark style rule, as tableau_set_color_palette writes them
    for enc in table.findall(
        "style/style-rule[@element='mark']/encoding[@attr='color']"
    ):
        nested = enc.find("color-palette")
        palette = enc.get("palette") or (
            nested.get("name") if nested is not None else None
        )
        if palette:
            encodings.setdefault("color_palettes", [])
            encodings["color_palettes"].append({enc.get("field", "?"): palette})

    # Global explicit mark colors (from style-rule)
    mark_colors = []
    for sr in style_marks:
        for fmt in sr.findall(".//format[@attr='mark-color']"):
            val = fmt.get("value")
            if val and val not in mark_colors:
                mark_colors.append(val)
    if mark_colors:
        encodings["explicit_colors"] = mark_colors

    info["encodings"] = encodings

    # --- Filters (and Measure Names usage) ---
    filters = []
    measure_names_used = False
    for filt in table.findall(".//filter"):
        col = filt.get("column", "?")
        if "[:Measure Names]" in col:
            measure_names_used = True

        f_info: dict[str, Any] = {
            "column": col,
            "class": filt.get("class", "?"),
        }
        # Categorical values
        gf = filt.find("groupfilter")
        if gf is not None:
            func = gf.get("function", "")
            f_info["function"] = func
            if func == "member":
                f_info["member"] = gf.get("member", "")
            elif func == "union":
                members = [
                    gf_sub.get("member", "?")
                    for gf_sub in gf.findall("groupfilter")
                    if gf_sub.get("member")
                ]
                f_info["members"] = members[:20]  # cap for readability
                if len(members) > 20:
                    f_info["members_note"] = f"({len(members)} total, showing first 20)"

        filters.append(f_info)
    info["filters"] = filters

    if measure_names_used:
        info["measure_names_active"] = True

    if "[:Measure Names]" in info.get(
        "rows_shelf", ""
    ) or "[:Measure Names]" in info.get("cols_shelf", ""):
        info["measure_names_on_shelf"] = True

    # --- Sorts ---
    sorts = []
    for sort in table.iter(*_SORT_TAGS):
        sorts.append(
            {
                "column": sort.get("column", "?"),
                "direction": sort.get("direction", "?"),
                "using": sort.get("using", ""),
            }
        )
    info["sorts"] = sorts

    # --- Pages shelf ---
    pages = table.find("pages")
    if pages is not None and pages.text:
        info["pages_shelf"] = pages.text.strip()

    # --- Reference Lines ---
    ref_lines = []
    for rl in ws.findall(".//reference-line"):
        col = rl.get("axis-column", "?")
        label = rl.get("label-type", "?")
        value = rl.get("value", "?")
        ref_lines.append(f"Axis: {col}, Label: {label}, Value: {value}")
    if ref_lines:
        info["reference_lines"] = ref_lines

    # --- Worksheet Formatting (Background/Font) ---
    ws_formatting = []
    for sr in ws.findall(".//style-rule[@element='worksheet']"):
        for f in sr.findall(".//format"):
            ws_formatting.append(f"{f.get('attr')}={f.get('value')}")
    for sr in ws.findall(".//style-rule[@element='cell']"):
        for f in sr.findall(".//format"):
            ws_formatting.append(f"cell-{f.get('attr')}={f.get('value')}")
    if ws_formatting:
        info["worksheet_formatting"] = ws_formatting

    return info


def _analyze_dashboard(db: etree._Element) -> dict[str, Any]:
    """Extract layout configuration from a single dashboard element.

    Returns:
        The dashboard's size and zones.
    """
    info: dict[str, Any] = {"name": db.get("name", "unnamed")}

    # Size
    size = db.find("size")
    if size is not None:
        info["width"] = size.get("maxwidth", size.get("width", "?"))
        info["height"] = size.get("maxheight", size.get("height", "?"))
        info["sizing_mode"] = size.get("sizing-mode", "automatic")

    # Zones (worksheet placements and other elements)
    zones = []
    for zone in db.findall(".//zone"):
        z_info: dict[str, Any] = {"type": zone.get("type-v2", zone.get("type", "?"))}

        # --- Extracts Content ---
        if z_info["type"] in ["text", "title"]:
            text_runs = zone.findall(".//formatted-text/run")
            if text_runs:
                content = "".join(run.text for run in text_runs if run.text)
                if content.strip():
                    z_info["content"] = content.strip()
        elif z_info["type"] in ("bitmap", "image", "web"):
            url = zone.get("url") or zone.get("image-file-url") or zone.get("param", "")
            if url:
                z_info["url"] = url

        z_name = zone.get("name")
        if z_name:
            z_info["name"] = z_name
        z_param = zone.get("param")
        if z_param and z_info["type"] not in ("bitmap", "image", "web"):
            z_info["worksheet"] = z_param
        # Position info
        for attr in ("w", "h", "x", "y"):
            val = zone.get(attr)
            if val:
                z_info[attr] = val
        if z_info.get("worksheet") or z_info.get("name") or z_info.get("type"):
            zones.append(z_info)
    info["zones"] = zones

    # Dashboard actions are at the workbook level, we'll handle them separately
    return info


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


def _format_visual_analysis(analysis: dict[str, Any]) -> str:
    """Format the visual analysis dict into readable Markdown.

    Returns:
        The Markdown report.
    """
    lines = [f"# Visual Analysis: `{os.path.basename(analysis.get('filepath', ''))}`\n"]

    # Worksheets
    worksheets = analysis.get("worksheets", [])
    lines.append(f"## Worksheets ({len(worksheets)})\n")
    for ws in worksheets:
        lines.append(f"### 📊 {ws['name']}\n")

        if ws.get("datasources"):
            lines.append(f"**Datasources:** {', '.join(ws['datasources'])}")

        if ws.get("note"):
            lines.append(f"_Note: {ws['note']}_\n")
            continue

        if ws.get("rows_shelf"):
            lines.append(f"**Rows:** `{ws['rows_shelf']}`")
        if ws.get("cols_shelf"):
            lines.append(f"**Columns:** `{ws['cols_shelf']}`")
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
                    lines.append(
                        f"- **{enc_name}:** {', '.join(f'`{f}`' for f in fields)}"
                    )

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

        # Dashboards
    dashboards = analysis.get("dashboards", [])
    if dashboards:
        lines.append(f"## Dashboards ({len(dashboards)})\n")
        for db in dashboards:
            lines.append(f"### 📋 {db['name']}\n")
            if db.get("width") and db.get("height"):
                lines.append(
                    f"**Size:** {db['width']} × {db['height']} (mode: {db.get('sizing_mode', '?')})"
                )

            zones = db.get("zones", [])
            if zones:
                ws_zones = [z for z in zones if z.get("worksheet")]
                other_zones = [
                    z for z in zones if not z.get("worksheet") and z.get("type")
                ]

                if ws_zones:
                    lines.append(f"\n**Worksheet placements ({len(ws_zones)}):**")
                    for z in ws_zones:
                        pos = ""
                        if z.get("x") and z.get("y"):
                            pos = f" at ({z['x']},{z['y']})"
                        size = ""
                        if z.get("w") and z.get("h"):
                            size = f" [{z['w']}×{z['h']}]"
                        lines.append(
                            f"- **{z['worksheet']}**{pos}{size} (type: {z['type']})"
                        )

                if other_zones:
                    lines.append(f"\n**Other elements ({len(other_zones)}):**")
                    for z in other_zones:
                        name_str = f"**{z.get('name', 'Unnamed')}**"
                        details = [f"type: {z.get('type')}"]
                        if z.get("content"):
                            details.append(f"text: `{z['content']}`")
                        if z.get("url"):
                            details.append(f"url: `{z['url']}`")
                        lines.append(f"- {name_str} ({', '.join(details)})")
            lines.append("")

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
        description="Specific worksheet name to analyze. If omitted, analyzes all worksheets.",
    )
    dashboard_name: str | None = Field(
        default=None,
        description="Specific dashboard name to analyze. If omitted, analyzes all dashboards.",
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

    Returns details about each worksheet's shelf contents (rows, columns),
    mark types, visual encodings (color, size, shape, label, detail, tooltip),
    filters, sorts, and datasource dependencies. For dashboards, shows layout
    dimensions, worksheet placements with positions/sizes, and zone types.
    Also lists the workbook's actions (filter, highlight, URL, go-to-sheet,
    parameter, set).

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

    # --- Worksheets ---
    all_ws = root.findall(".//worksheet")
    if params.worksheet_name:
        all_ws = [
            ws
            for ws in all_ws
            if ws.get("name", "").lower() == params.worksheet_name.lower()
        ]
        if not all_ws:
            available = [ws.get("name", "?") for ws in root.findall(".//worksheet")]
            raise ToolFailure(
                f"Worksheet '{params.worksheet_name}' not found. "
                f"Available: {', '.join(available)}"
            )

    analysis["worksheets"] = [_analyze_worksheet(ws) for ws in all_ws]

    # --- Dashboards ---
    all_db = root.findall(".//dashboard")
    if params.dashboard_name:
        all_db = [
            db
            for db in all_db
            if db.get("name", "").lower() == params.dashboard_name.lower()
        ]
        if not all_db:
            available = [db.get("name", "?") for db in root.findall(".//dashboard")]
            raise ToolFailure(
                f"Dashboard '{params.dashboard_name}' not found. "
                f"Available: {', '.join(available)}"
            )

    analysis["dashboards"] = [_analyze_dashboard(db) for db in all_db]

    # --- Actions ---
    analysis["actions"] = _analyze_actions(root)

    return _format_visual_analysis(analysis)
