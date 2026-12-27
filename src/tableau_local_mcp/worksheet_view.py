"""Reads a worksheet's visual configuration into a dict, kept apart from formatting it."""

from typing import Any

from lxml import etree

from tableau_local_mcp.field_reading import _instance_label
from tableau_local_mcp.field_uses import _measure_values
from tableau_local_mcp.xml_order import _SORT_TAGS


def _analyze_worksheet(
    ws: etree._Element, instances: dict[tuple[str, str], tuple[str, str]]
) -> dict[str, Any]:
    """Extract visual configuration from a single worksheet element.

    Args:
        ws: The worksheet.
        instances: The workbook's column instances, from ``_instance_columns``.

    Returns:
        The worksheet's visual configuration.
    """
    info: dict[str, Any] = {"name": ws.get("name", "unnamed")}

    # --- Measures behind [Multiple Values] ---
    root = ws.getroottree().getroot()
    labels = [
        _instance_label(root, ds_name, instance, instances)
        for ds_name, instance in _measure_values(root, ws)
    ]
    if labels:
        info["measure_values"] = labels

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
