"""Reads a worksheet's visual configuration into a dict, and formats it for a reply.

``_analyze_worksheet`` collects the data; ``_overview_line`` and ``_detail_block`` format
it. The overview names fields readably (``SUM(Amount)``), the details in short form
(``sum:Amount:qk``), so a reply's field can be passed on to another tool.
"""

from collections.abc import Callable
from typing import Any

from lxml import etree

from tableau_local_mcp.field_reading import _ENCODINGS, _chains, _instance_label
from tableau_local_mcp.field_refs import _TABLE_CALC_PREFIXES
from tableau_local_mcp.field_uses import (
    _MEASURE_NAMES,
    _MULTIPLE_VALUES,
    _measure_values,
    _sheet_datasource,
)
from tableau_local_mcp.formula_text import _split_chain, _unbracket
from tableau_local_mcp.palette_xml import _sheet_palettes
from tableau_local_mcp.reply_stop import _quoted, _wrap
from tableau_local_mcp.value_keys import _bare_key
from tableau_local_mcp.worksheet_xml import _hidden_gridlines
from tableau_local_mcp.xml_helpers import _ds_label
from tableau_local_mcp.xml_order import _SORT_TAGS

# Stored sort direction -> the word a reply shows
_DIRECTIONS = {"ASC": "ascending", "DESC": "descending"}

# Hidden grid line directions ("gridlines" of _analyze_worksheet) -> the text a reply shows
_GRIDLINES = {
    "all": "hidden",
    "rows": "horizontal hidden",
    "cols": "vertical hidden",
}


def _ref_line_label(line: dict[str, str]) -> str:
    """Write a reference line's label: its own text, else its label type.

    Returns:
        ``"Target"`` in double quotes, ``automatic`` or ``""`` for no label setting.
    """
    return f'"{line["label"]}"' if line.get("label") else line["label-type"]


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
    own = _sheet_datasource(root, ws)
    info["own_ds"] = own.get("name", "") if own is not None else ""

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
    columns_elem = table.find("cols")
    info["rows_shelf"] = (
        rows_elem.text.strip() if rows_elem is not None and rows_elem.text else ""
    )
    info["columns_shelf"] = (
        columns_elem.text.strip()
        if columns_elem is not None and columns_elem.text
        else ""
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
    # Palettes of the sheet's or the datasource's mark style rule, as Tableau reads them
    palettes = _sheet_palettes(root, table)
    if palettes:
        encodings.setdefault("color_palettes", [])
        encodings["color_palettes"] += palettes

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

        filters.append({"column": col, "class": filt.get("class", "?")})
    info["filters"] = filters

    if measure_names_used:
        info["measure_names_active"] = True

    if "[:Measure Names]" in info.get(
        "rows_shelf", ""
    ) or "[:Measure Names]" in info.get("columns_shelf", ""):
        info["measure_names_on_shelf"] = True

    # --- Sorts ---
    sorts = []
    for sort in table.iter(*_SORT_TAGS):
        sorts.append(
            {
                "column": sort.get("column", "?"),
                "direction": sort.get("direction", "?"),
                "using": sort.get("using", ""),
                # The values of a manual order, in their order, without their quotes
                "order": [
                    _bare_key(b.text or "") for b in sort.iterfind("dictionary/bucket")
                ]
                if sort.tag == "manual-sort"
                else [],
            }
        )
    info["sorts"] = sorts

    # --- Pages shelf ---
    pages = table.find("pages")
    if pages is not None and pages.text:
        info["pages_shelf"] = pages.text.strip()

    # --- Reference Lines ---
    # A constant line stores its value; any other line only its formula (average, ...)
    lines = [
        {
            "id": rl.get("id", ""),
            "axis-column": rl.get("axis-column", ""),
            "label-type": rl.get("label-type", ""),
            "label": rl.get("label", ""),
            "value": rl.get("value") or rl.get("formula", ""),
        }
        for rl in ws.findall(".//reference-line")
    ]
    if lines:
        info["ref_lines"] = lines

    # --- Worksheet Formatting (Background/Font) ---
    # Tableau shows the sheet background of the 'table' rule and ignores one in
    # 'worksheet'; 'table' also holds band-size, which belongs to row banding.
    ws_formatting = []
    for sr in ws.findall(".//style-rule[@element='worksheet']"):
        for f in sr.findall(".//format"):
            if f.get("attr") != "background-color":
                ws_formatting.append(f"{f.get('attr')}={f.get('value')}")
    for sr in ws.findall(".//style-rule[@element='table']"):
        for f in sr.findall("format[@attr='background-color']"):
            ws_formatting.append(f"background-color={f.get('value')}")
    for sr in ws.findall(".//style-rule[@element='cell']"):
        for f in sr.findall(".//format"):
            ws_formatting.append(f"cell-{f.get('attr')}={f.get('value')}")
    if ws_formatting:
        info["worksheet_formatting"] = ws_formatting

    hidden = _hidden_gridlines(table)
    if hidden == {"rows", "cols"}:
        info["gridlines"] = "all"
    elif hidden:
        info["gridlines"] = next(iter(hidden))

    return info


def _split_ref(chain: str) -> tuple[str, str] | None:
    """Split a stored chain after its datasource part.

    Returns:
        ``[ds].[inst]`` as ``("ds", "[inst]")``; None for a chain without a datasource
        part.
    """
    split = _split_chain(chain)
    if split is None:
        return None
    return _unbracket(split[0]), split[1]


def _measure_list(measures: list[str]) -> str:
    """Name Measure Values with the measures it shows.

    Returns:
        ``Measure Values (SUM(A), row count)``; ``Measure Values`` without measures.
    """
    if not measures:
        return "Measure Values"
    return f"Measure Values ({', '.join(_quoted(m) for m in measures)})"


def _readable_ref(
    root: etree._Element,
    chain: str,
    instances: dict[tuple[str, str], tuple[str, str]],
    measures: list[str],
) -> str:
    """Return the readable name of a stored chain, as the overview shows it.

    Args:
        root: The workbook.
        chain: The stored chain, e.g. ``[federated.a].[sum:Amount:qk]``.
        instances: The workbook's column instances, from ``_instance_columns``.
        measures: The readable names of the measures behind Measure Values.

    Returns:
        ``SUM(Amount)`` from ``_instance_label``, a plain field's caption,
        ``Measure Names``, or ``Measure Values (SUM(A), row count)``.
    """
    parts = _split_ref(chain)
    if parts is None:
        return _unbracket(chain)
    ds_name, rest = parts
    if rest == _MEASURE_NAMES:
        return "Measure Names"
    if rest == _MULTIPLE_VALUES:
        return _measure_list(measures)
    if (ds_name, rest) not in instances:
        # A plain field, e.g. a set or a filter column: read as an underived instance
        instances = {(ds_name, rest): (rest, "")}
    return _instance_label(root, ds_name, rest, instances)


def _short_ref(own_ds: str, chain: str, measures: list[str]) -> str:
    """Return the short form of a stored chain, as the details show it.

    A field of the sheet's own datasource drops its datasource part. A table
    calculation, or a field of another datasource, keeps the long form, since the
    short form would not name it uniquely.

    Args:
        own_ds: The name of the datasource the sheet's bare chains belong to.
        chain: The stored chain.
        measures: The readable names of the measures behind Measure Values.

    Returns:
        ``sum:Amount:qk``, ``Measure Names``, ``Measure Values (…)`` or the chain as
        stored.
    """
    parts = _split_ref(chain)
    if parts is None:
        return chain
    ds_name, rest = parts
    if rest == _MEASURE_NAMES:
        return "Measure Names"
    if rest == _MULTIPLE_VALUES:
        return _measure_list(measures)
    prefix = _unbracket(rest).split(":", 1)[0]
    if ds_name != own_ds or prefix in _TABLE_CALC_PREFIXES:
        return chain
    return _unbracket(rest)


def _listed(form: str, chain: str) -> str:
    """Prepare a field's name for a comma-separated list.

    Measure Values keeps its parentheses unquoted: they already hold its measures
    together.

    Returns:
        The name through ``_quoted``; Measure Values as it is.
    """
    return form if chain.endswith(_MULTIPLE_VALUES) else _quoted(form)


def _shelf(text: str, form: Callable[[str], str]) -> str:
    """Rewrite each chain of a stored shelf text, keeping everything between them.

    Nesting `` / ``, crossing `` * ``, side by side `` + `` (one axis each) and the
    parentheses of blended axes stay as stored.

    Returns:
        The shelf text with every chain replaced by ``form(chain)``.
    """
    for chain in _chains(text, formula=False):
        text = text.replace(chain, form(chain))
    return text


def _marks(info: dict[str, Any], *, panes: bool) -> str:
    """Write the mark types, joined with ``/``, and the axis layout.

    Args:
        info: The worksheet's dict from ``_analyze_worksheet``.
        panes: Whether to name multiple panes without a dual axis.

    Returns:
        E.g. ``Bar/Line, dual axis``.
    """
    text = "/".join(sorted(info.get("mark_type", ["automatic"])))
    if info.get("dual_axis"):
        text += ", dual axis"
    elif panes and info.get("multiple_panes"):
        text += ", multiple panes"
    return text


def _encodings(info: dict[str, Any]) -> list[tuple[str, list[str]]]:
    """Return the field encodings by the kind a reply names them.

    ``text`` is shown as ``label`` and ``lod`` as ``detail``; kinds that end up equal
    are merged. Palettes and explicit colours are left out.

    Returns:
        (kind, chains) per kind, in collection order, each chain once.
    """
    merged: dict[str, list[str]] = {}
    for tag, chains in info.get("encodings", {}).items():
        if tag in ("color_palettes", "explicit_colors"):
            continue
        kind = _ENCODINGS.get(tag, tag)
        merged[kind] = list(dict.fromkeys(merged.get(kind, []) + chains))
    return list(merged.items())


def _overview_line(
    root: etree._Element,
    info: dict[str, Any],
    instances: dict[tuple[str, str], tuple[str, str]],
) -> str:
    """Write one readable line about a worksheet.

    Args:
        root: The workbook.
        info: The worksheet's dict from ``_analyze_worksheet``.
        instances: The workbook's column instances, from ``_instance_columns``.

    Returns:
        E.g. ``Sales by Region: Region × SUM(Sales); Bar; color Profit Ratio; filters
        Category, Region``; ``Name: no view`` for a sheet without a view.
    """
    name = info["name"]
    if "note" in info:
        return f"{name}: no view"
    measures = info.get("measure_values", [])

    def label(chain: str) -> str:
        return _listed(_readable_ref(root, chain, instances, measures), chain)

    parts: list[str] = []
    sides = [
        _shelf(info.get(key, ""), label) for key in ("rows_shelf", "columns_shelf")
    ]
    shelves = " × ".join(side for side in sides if side)
    if shelves:
        parts.append(shelves)
    parts.append(_marks(info, panes=False))
    for kind, chains in _encodings(info):
        parts.append(f"{kind} {', '.join(dict.fromkeys(map(label, chains)))}")
    filters = [label(f["column"]) for f in info.get("filters", [])]
    if filters:
        parts.append(f"filters {', '.join(dict.fromkeys(filters))}")
    return f"{name}: {'; '.join(parts)}"


def _header(root: etree._Element, info: dict[str, Any]) -> str:
    """Write the first line of a worksheet's details.

    Returns:
        ``Name (datasource Sales)`` or ``Name (datasources Sales, Returns)``, by
        caption, the sheet's own datasource first; the name alone without any.
    """
    tops = {ds.get("name", ""): ds for ds in root.findall("./datasources/datasource")}
    own = info.get("own_ds", "")
    names = dict.fromkeys(([own] if own else []) + info.get("datasources", []))
    captions = [_quoted(_ds_label(tops[n]) if n in tops else n) for n in names]
    if not captions:
        return str(info["name"])
    word = "datasource" if len(captions) == 1 else "datasources"
    return f"{info['name']} ({word} {', '.join(captions)})"


def _detail_block(
    root: etree._Element, info: dict[str, Any], measures: list[str]
) -> str:
    """Write the details of one worksheet, one ``label: value`` line each.

    Fields are in short form (``sum:Amount:qk``), so they can be passed to other tools;
    a line without a value is left out.

    Args:
        root: The workbook.
        info: The worksheet's dict from ``_analyze_worksheet``.
        measures: The readable names of the measures behind Measure Values.

    Returns:
        The header line, then the title, shelves, marks, totals, encodings, colours,
        filters, sorts, reference lines, formatting and hidden grid lines.
    """
    own = info.get("own_ds", "")

    def short(chain: str) -> str:
        return _listed(_short_ref(own, chain, measures), chain)

    lines = [_header(root, info)]
    if info.get("title"):
        lines.append(f'title: "{info["title"]}"')
    if "note" in info:
        lines.append("view: none")
        return "\n".join(lines)
    for label, key in (
        ("rows", "rows_shelf"),
        ("columns", "columns_shelf"),
        ("pages", "pages_shelf"),
    ):
        if info.get(key):
            lines.append(f"{label}: {_shelf(info[key], short)}")
    lines.append(f"marks: {_marks(info, panes=True)}")
    if info.get("totals"):
        lines.append(f"totals: {', '.join(info['totals'])}")

    encodings = info.get("encodings", {})
    kinds = _encodings(info)
    palettes = encodings.get("color_palettes", [])
    if palettes and "color" not in dict(kinds):
        kinds.insert(0, ("color", []))
    for kind, chains in kinds:
        values = [short(chain) for chain in chains]
        if kind == "color":
            for column, palette in (p for item in palettes for p in item.items()):
                on = "" if column in chains or column == "?" else f" on {short(column)}"
                values.append(f"palette {palette}{on}")
        lines.append(f"{kind}: {', '.join(dict.fromkeys(values))}")
    if encodings.get("explicit_colors"):
        lines.append(f"explicit colors: {', '.join(encodings['explicit_colors'])}")

    filters = [f"{short(f['column'])} ({f['class']})" for f in info.get("filters", [])]
    if filters:
        lines.append(f"filters: {', '.join(filters)}")
    sorts, manual = [], []
    for sort in info.get("sorts", []):
        # A manual order has no direction a reader can see: only its values
        if sort.get("order"):
            manual += _wrap(f"manual sort {short(sort['column'])}", sort["order"])
            continue
        text = short(sort["column"])
        direction = _DIRECTIONS.get(sort["direction"], sort["direction"])
        if direction and direction != "?":
            text += f" {direction}"
        if sort.get("using"):
            text += f" by {short(sort['using'])}"
        sorts.append(text)
    if sorts:
        lines.append(f"sorts: {', '.join(sorts)}")
    lines += manual
    ref_lines = []
    for line in info.get("ref_lines", []):
        text = " ".join(p for p in (line["id"], "on", short(line["axis-column"])) if p)
        if label := _ref_line_label(line):
            text += f", label {label}"
        if line["value"]:
            text += f", value {line['value']}"
        ref_lines.append(text)
    if ref_lines:
        lines.append(f"reference lines: {'; '.join(ref_lines)}")
    if info.get("worksheet_formatting"):
        lines.append(f"formatting: {', '.join(info['worksheet_formatting'])}")
    if info.get("gridlines"):
        lines.append(f"grid lines: {_GRIDLINES[info['gridlines']]}")
    return "\n".join(lines)
