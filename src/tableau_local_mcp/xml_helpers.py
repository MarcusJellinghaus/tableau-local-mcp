"""Shared helpers for finding and inserting elements in workbook XML."""

import re
from typing import Any

from lxml import etree


def _find_datasource(
    tree: etree._ElementTree, datasource_name: str | None
) -> tuple[etree._Element, str]:
    """Find a datasource element by name.

    If name is None and there's exactly one non-Parameters datasource, it is
    returned automatically.

    Returns:
        (datasource_element, datasource_caption_or_name).

    Raises:
        ValueError: If the workbook has no datasources, the name is missing or
            ambiguous, or no datasource matches it.
    """
    root = tree.getroot()
    all_ds = root.findall(".//datasource")
    # Filter out the internal "Parameters" datasource
    real_ds = [
        ds
        for ds in all_ds
        if ds.get("name", "") != "Parameters"
        and ds.get("caption", ds.get("name", "")) != "Parameters"
    ]

    if not real_ds:
        raise ValueError("No datasources found in this workbook.")

    if datasource_name is None:
        if len(real_ds) == 1:
            ds = real_ds[0]
            return ds, ds.get("caption", ds.get("name", "unknown"))
        names = [ds.get("caption", ds.get("name", "?")) for ds in real_ds]
        raise ValueError(
            f"Multiple datasources found. Please specify datasource_name. "
            f"Available: {', '.join(names)}"
        )

    # 1. Exact match on internal name first
    for ds in real_ds:
        if ds.get("name", "").lower() == datasource_name.lower():
            return ds, ds.get("caption", "") or ds.get("name", "")

    # 2. Match on caption
    caption_matches = []
    for ds in real_ds:
        if ds.get("caption", "").lower() == datasource_name.lower():
            caption_matches.append(ds)

    if len(caption_matches) == 1:
        return caption_matches[0], caption_matches[0].get(
            "caption", ""
        ) or caption_matches[0].get("name", "")
    elif len(caption_matches) > 1:
        names = [
            f"'{ds.get('caption', '')}' (internal: {ds.get('name', '')})"
            for ds in caption_matches
        ]
        raise ValueError(
            f"Multiple datasources found with caption '{datasource_name}'. "
            f"Please disambiguate by using the internal name instead. "
            f"Matches: {', '.join(names)}"
        )

    names = [ds.get("caption", ds.get("name", "?")) for ds in real_ds]
    raise ValueError(
        f"Datasource '{datasource_name}' not found. Available: {', '.join(names)}"
    )


def _sanitize_field_name(name: str) -> str:
    """Convert a display name to a Tableau internal column name.

    Returns:
        The internal column name, like [Calculation_XXX].
    """
    safe = re.sub(r"[^a-zA-Z0-9_]", "_", name)
    return f"[Calculation_{safe}]"


# Tableau DTD element order for a datasource
_DS_ELEMENT_ORDER = [
    "repository-location",
    "connection",
    "utility-dimensions",
    "dimension",
    "overridable-settings",
    "aliases",
    "column",
    "column-instance",
    "group",
    "mapped-images",
    "drill-paths",
    "unlinked-server-hierarchies",
    "folders-common",
    "folders-parameters",
    "actions",
    "calculated-members",
    "extract",
    "layout",
    "style",
    "semantic-values",
    "date-options",
    "default-date-format",
    "default-sorts",
    "field-sort-info",
    "datasource-dependencies",
    "explainability",
    "filter",
    "object-graph",
]


def _insert_in_ds_order(ds: etree._Element, tag: str) -> etree._Element:
    """Create and insert a child element into a datasource at the correct DTD position.

    Tableau's XML schema requires elements in a strict order. This function
    finds the right insertion point by checking what elements already exist
    and placing the new element after the last element of the same or earlier type.

    Returns:
        The newly created element (already inserted into ds).
    """
    # Find the index of this tag in the order
    try:
        tag_idx = _DS_ELEMENT_ORDER.index(tag)
    except ValueError:
        # Unknown tag — append at end
        elem = etree.SubElement(ds, tag)
        return elem

    # Find the correct insertion position:
    # After the last child whose tag is at the same or earlier position in the order
    insert_pos = 0
    for i, child in enumerate(ds):
        child_tag = child.tag
        try:
            child_idx = _DS_ELEMENT_ORDER.index(child_tag)
        except ValueError:
            continue
        if child_idx <= tag_idx:
            insert_pos = i + 1

    elem = etree.Element(tag)
    ds.insert(insert_pos, elem)
    return elem


# Mapping from qualifier prefix to column-instance derivation attribute
_PREFIX_TO_DERIVATION = {
    "none": "None",
    "sum": "Sum",
    "usr": "User",
    "avg": "Avg",
    "cnt": "Count",
    "ctd": "CountD",
    "min": "Min",
    "max": "Max",
    "mn": "Month",
    "tmn": "Month-Trunc",
    "yr": "Year",
    "tyr": "Year-Trunc",
    "qr": "Quarter",
    "twk": "Week-Trunc",
}


def _resolve_field_full(
    simple_name: str, ds_elem: etree._Element, ds_name: str
) -> dict[str, Any] | None:
    """Resolve a field name to qualified ref plus column/column-instance metadata.

    Returns:
        Dict with keys qualified_ref, qualified_name, column_elem, internal_name,
        prefix, suffix, derivation and ci_type, or None when no column matches.
    """
    clean = simple_name.strip("<>[] \t")
    if not clean:
        return None

    explicit_prefix = None
    explicit_suffix = None

    # Try parsing explicit formatting like prefix:name:suffix
    # e.g., qr:Order Date:ok
    parts = clean.split(":")
    if len(parts) == 3:
        explicit_prefix = parts[0]
        clean = parts[1]
        explicit_suffix = parts[2]

    # Strip " (Custom SQL Query)" for robust matching
    clean = clean.replace(" (Custom SQL Query)", "")

    # Search: caption first, then internal name
    for match_by in ("caption", "internal"):
        for col in ds_elem.findall(".//column"):
            caption = col.get("caption", "").replace(" (Custom SQL Query)", "")
            name = col.get("name", "")
            internal = name.strip("[]").replace(" (Custom SQL Query)", "")

            if match_by == "caption" and caption.lower() != clean.lower():
                continue
            if match_by == "internal" and internal.lower() != clean.lower():
                continue

            role = col.get("role", "dimension")
            col_type = col.get("type", "nominal")
            has_calc = col.find(".//calculation") is not None

            # Determine qualifier
            prefix = explicit_prefix
            suffix = explicit_suffix

            if not prefix or not suffix:
                if role == "measure":
                    prefix = prefix or ("usr" if has_calc else "sum")
                    suffix = suffix or "qk"
                else:
                    prefix = prefix or "none"
                    suffix = suffix or ("ok" if col_type == "ordinal" else "nk")

            qualified_name = f"[{prefix}:{name.strip('[]')}:{suffix}]"
            full_ref = f"[{ds_name}].{qualified_name}"
            derivation = _PREFIX_TO_DERIVATION.get(prefix, "None")
            ci_type = (
                "quantitative"
                if suffix == "qk"
                else ("ordinal" if suffix == "ok" else "nominal")
            )

            return {
                "qualified_ref": full_ref,
                "qualified_name": qualified_name,
                "column_elem": col,
                "internal_name": internal,
                "prefix": prefix,
                "suffix": suffix,
                "derivation": derivation,
                "ci_type": ci_type,
            }

    return None


def _build_shelf(refs: list[str]) -> str:
    """Join qualified refs as Tableau nests them on a shelf: a, or (a / b / …); "" for no refs.

    Returns:
        The shelf text; "" for no refs, so callers can clear the shelf with ``or None``.
    """
    if not refs:
        return ""
    if len(refs) == 1:
        return refs[0]
    return "(" + " / ".join(refs) + ")"


def _table_style_rule(table: etree._Element, element: str) -> etree._Element:
    """Find or create <style> in <table> (right after <view>) and its <style-rule element=…>.

    The schema allows <style> in a worksheet's <table> only after <view>, not in <worksheet>.

    Returns:
        The <style-rule> element with the given ``element`` attribute.
    """
    style = table.find("style")
    if style is None:
        style = etree.Element("style")
        view = table.find("view")
        table.insert(table.index(view) + 1 if view is not None else 0, style)
    for rule in style.findall("style-rule"):
        if rule.get("element") == element:
            return rule
    return etree.SubElement(style, "style-rule", element=element)


_COMMAND_TYPES = {
    "tsc:tsl-filter": "filter",
    "tsc:brush": "highlight",
    "tsc:tsl-navigate": "url",
}


def _action_info(action: etree._Element) -> tuple[str, str]:
    """Return (type, url) of an action: type from its command, else type-v2/type; url from the url param.

    Tableau names the action type only in the command (``tsc:tsl-filter`` etc.),
    so the command name must not be shown as type or URL.

    Returns:
        The action type ("" if unknown) and the URL ("" if the action has none).
    """
    command = action.find("command")
    name = command.get("command", "") if command is not None else ""
    action_type = _COMMAND_TYPES.get(name) or action.get(
        "type-v2", action.get("type", "")
    )
    url = ""
    if command is not None:
        for param in command.findall("param"):
            if param.get("name") == "url":
                url = param.get("value", "")
                break
    return action_type, url


def _find_ws_datasource(
    root: etree._Element, ws: etree._Element, datasource_name: str | None = None
) -> tuple[etree._Element, str]:
    """Find the primary datasource used by a worksheet.

    Strategy:
    1. If datasource_name provided, find it directly
    2. Look at worksheet's datasource-dependencies (skip Parameters)
    3. Look at rows/cols field references for datasource name
    4. Fall back to first non-Parameters datasource in workbook

    Returns:
        (datasource_element, ds_internal_name).

    Raises:
        ValueError: If the workbook has no datasources, or datasource_name
            matches none of them.
    """
    # All top-level datasources (with columns defined)
    top_ds = {}
    for ds in root.findall("./datasources/datasource"):
        name = ds.get("name", "")
        if name != "Parameters":
            top_ds[name] = ds

    if not top_ds:
        raise ValueError("No datasources found in this workbook.")

    # If specific datasource requested
    if datasource_name:
        for name, ds in top_ds.items():
            cap = ds.get("caption", "")
            if datasource_name in (cap, name):
                return ds, name
        avail = [f"{ds.get('caption', '')} ({n})" for n, ds in top_ds.items()]
        raise ValueError(
            f"Datasource '{datasource_name}' not found. Available: {', '.join(avail)}"
        )

    # Auto-detect from worksheet datasource-dependencies
    ws_ds_names = set()
    for dep in ws.findall(".//datasource-dependencies"):
        dep_ds = dep.get("datasource", "")
        if dep_ds and dep_ds != "Parameters" and dep_ds in top_ds:
            ws_ds_names.add(dep_ds)

    # Also check rows/cols text for datasource references
    table = ws.find(".//table")
    if table is not None:
        for elem_name in ("rows", "cols"):
            elem = table.find(elem_name)
            if elem is not None and elem.text:
                for ds_name in top_ds:
                    if ds_name in elem.text:
                        ws_ds_names.add(ds_name)

    if len(ws_ds_names) == 1:
        name = ws_ds_names.pop()
        return top_ds[name], name
    elif len(ws_ds_names) > 1:
        # Return the first one that has the most columns (primary datasource)
        best = max(ws_ds_names, key=lambda n: len(top_ds[n].findall("column")))
        return top_ds[best], best

    # Fallback: if only one datasource in workbook
    if len(top_ds) == 1:
        name = list(top_ds.keys())[0]
        return top_ds[name], name

    # Multiple datasources, can't determine — pick the one with most columns
    best_name = max(top_ds.keys(), key=lambda n: len(top_ds[n].findall("column")))
    return top_ds[best_name], best_name


def _find_column_in_ds(ds: etree._Element, field_name: str) -> etree._Element | None:
    """Find a column element in a datasource by caption or name.

    Returns:
        The column element, or None when no column matches.
    """
    for col in ds.findall("column"):
        cap = col.get("caption", "")
        name = col.get("name", "").strip("[]")
        role = col.get("role", "")
        if role and (cap == field_name or name == field_name):
            return col
    # Also search nested (less common)
    for col in ds.findall(".//column"):
        cap = col.get("caption", "")
        name = col.get("name", "").strip("[]")
        role = col.get("role", "")
        if role and (cap == field_name or name == field_name):
            return col
    return None
