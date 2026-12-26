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
    # Only top-level datasources: worksheets hold references with the same names
    all_ds = root.findall("./datasources/datasource")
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


def _own_columns(ds: etree._Element) -> list[etree._Element]:
    """Return the datasource's columns in document order, without the copies in <datasource-dependencies>.

    A column inside <datasource-dependencies> is a copy of a field of another
    datasource (a parameter, or a calculated field) that a formula of this
    datasource uses; it is not a field of this datasource. Columns in
    <connection>, <extract>, the object graph and statistical models stay in.

    Returns:
        The datasource's own <column> elements, in document order.
    """
    return [
        col
        for col in ds.iter("column")
        if next(col.iterancestors("datasource-dependencies"), None) is None
    ]


def _check_sheet_name(
    root: etree._Element, name: str, own: etree._Element | None = None
) -> str:
    """Check a new worksheet, dashboard or story name against all sheets, ignoring case.

    Only direct children of <worksheets> and <dashboards> count: stories hold nested
    <worksheet> and <dashboard> elements. ``own`` (the sheet being renamed) is skipped,
    so a sheet keeps its own name in another case.

    Returns:
        The name without outer whitespace.

    Raises:
        ValueError: If the name is blank or another sheet has it.
    """
    clean = name.strip()
    if not clean:
        raise ValueError("A name can't be blank.")
    sheets = root.findall("./worksheets/worksheet") + root.findall(
        "./dashboards/dashboard"
    )
    for elem in sheets:
        existing = elem.get("name", "")
        if elem is own or not existing or existing.lower() != clean.lower():
            continue
        if elem.tag == "worksheet":
            kind = "worksheet"
        elif elem.get("type") == "storyboard":
            kind = "story"
        else:
            kind = "dashboard"
        raise ValueError(f"A {kind} named '{existing}' already exists.")
    return clean


def _dependency_copies(
    root: etree._Element, datasource: str, column_name: str
) -> list[etree._Element]:
    """Return the copies of a field in every <datasource-dependencies> of the workbook.

    A copy is a <column> named ``column_name`` directly in a
    <datasource-dependencies datasource=``datasource``>: in sheets, dashboards, actions,
    shared views, stories, other datasources or <datasource-relationships>. Copies inside a
    story point's <currentDeltas> or <capturedDeltas> are left out: they hold what that story
    point saved. Names are compared through ``get`` because they may hold apostrophes,
    which an XPath literal can't.

    Returns:
        The copy <column> elements in document order; [] when there are none.
    """
    copies: list[etree._Element] = []
    for deps in root.iter("datasource-dependencies"):
        if deps.get("datasource") != datasource:
            continue
        if any(
            a.tag in ("currentDeltas", "capturedDeltas") for a in deps.iterancestors()
        ):
            continue
        copies += [c for c in deps.findall("column") if c.get("name") == column_name]
    return copies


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


# Child order of <workbook>, from WorkbookFile-CT in twb_2026.3.0.xsd
_WORKBOOK_ORDER = [
    "document-format-change-manifest",
    "repository-location",
    "preferences",
    "style-theme",
    "style",
    "local-data",
    "datasources",
    "datasource-relationships",
    "mapsources",
    "shared-views",
    "actions",
    "worksheets",
    "dashboards",
    "windows",
    "datagraph",
    "thumbnails",
    "external",
    "referenced-extensions",
    "explain-data",
    "data-orientation",
    "tab-agent-config",
    "accelerator-details",
    "workbook-optimizer",
]

# Child order of <actions>, from ActionList-ActionList-CT in twb_2026.3.0.xsd
_ACTIONS_ORDER = [
    "action",
    "datasources",
    "datasource-dependencies",
    "nav-action",
    "edit-group-action",
    "edit-parameter-action",
]

# Child order of <dashboard>, from DashboardDoc-G in twb_2026.3.0.xsd
_DASHBOARD_ORDER = [
    "layout-options",
    "repository-location",
    "style",
    "size",
    "datasources",
    "datasource-dependencies",
    "zones",
    "devicelayouts",
    "simple-id",
]


# Raw zone kinds -> the word the dashboard tools take
_ZONE_KINDS: dict[str, str] = {
    "visual": "worksheet",
    "layout-basic": "container",
    "empty": "blank",
    "bitmap": "image",
    "paramctrl": "parameter",
    "color": "color-legend",
    "size": "size-legend",
    "shape": "shape-legend",
}


def _zone_kind(zone: etree._Element) -> str:
    """Tell the kind of a dashboard zone in the words the dashboard tools take.

    The kind is read from ``type-v2``, then ``type`` (older files), then an
    attribute whose name ends in ``.type-v2`` or ``.type`` (prefixed forms such as
    ``_.fcp.X.true...type-v2``). A zone without a kind but with a name is a
    worksheet; a ``layout-flow`` with ``param`` ``vert`` or ``horz`` is that
    container. Kinds not in ``_ZONE_KINDS`` are returned unchanged.

    Returns:
        The tool word, the raw kind, or ``"?"`` for a zone with neither kind nor name.
    """
    raw = zone.get("type-v2") or zone.get("type")
    if not raw:
        raw = next(
            (
                str(value)
                for key, value in zone.attrib.items()
                if str(key).endswith((".type-v2", ".type")) and value
            ),
            None,
        )
    if not raw:
        return "worksheet" if zone.get("name") else "?"
    if raw == "layout-flow" and zone.get("param") in ("vert", "horz"):
        return str(zone.get("param"))
    return _ZONE_KINDS.get(raw, raw)


def _insert_in_order(
    parent: etree._Element, tag: str, order: list[str]
) -> etree._Element:
    """Create a child ``tag`` of ``parent`` at its place in the schema's child order.

    Tableau's XML schema requires children in a strict order. The new element goes
    after the last child whose tag comes at the same or an earlier place in
    ``order``; a tag not in ``order`` is appended. The order lists are
    ``_DS_ELEMENT_ORDER`` (datasource), ``_WORKBOOK_ORDER`` (workbook) and
    ``_DASHBOARD_ORDER`` (dashboard).

    Returns:
        The newly created element (already inserted into parent).
    """
    if tag not in order:
        return etree.SubElement(parent, tag)
    tag_idx = order.index(tag)
    insert_pos = 0
    for i, child in enumerate(parent):
        if child.tag in order and order.index(child.tag) <= tag_idx:
            insert_pos = i + 1
    elem = etree.Element(tag)
    parent.insert(insert_pos, elem)
    return elem


def _insert_in_ds_order(ds: etree._Element, tag: str) -> etree._Element:
    """Create a child ``tag`` of a datasource at its place in ``_DS_ELEMENT_ORDER``.

    Returns:
        The newly created element (already inserted into ds).
    """
    return _insert_in_order(ds, tag, _DS_ELEMENT_ORDER)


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
    "med": "Median",
    "mn": "Month",
    "tmn": "Month-Trunc",
    "yr": "Year",
    "tyr": "Year-Trunc",
    "qr": "Quarter",
    "tqr": "Quarter-Trunc",
    "wk": "Week",
    "twk": "Week-Trunc",
    "dy": "Day",
    "tdy": "Day-Trunc",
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

    # Direct columns first: the connection holds raw columns without role or type.
    # Never the copies of other datasources' fields in <datasource-dependencies>.
    columns = ds_elem.findall("column") + _own_columns(ds_elem)

    # Search: caption first, then internal name
    for match_by in ("caption", "internal"):
        for col in columns:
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


def _find_ws_datasource(
    root: etree._Element, ws: etree._Element, datasource_name: str | None = None
) -> tuple[etree._Element, str]:
    """Find the primary datasource used by a worksheet.

    Strategy:
    1. If datasource_name provided, find it directly
    2. Otherwise take the datasources the worksheet uses: those in its
       datasource-dependencies or named as ``[name]`` on rows/cols
    3. Of those (or of all, when none is used), the one with the most columns
       wins; on a tie, the first in workbook order

    Returns:
        (datasource_element, ds_internal_name).

    Raises:
        ValueError: If the workbook has no datasources, or datasource_name
            matches none of them.
    """
    # All top-level datasources, in workbook order
    top = [
        ds
        for ds in root.findall("./datasources/datasource")
        if ds.get("name", "") != "Parameters"
    ]

    if not top:
        raise ValueError("No datasources found in this workbook.")

    # If specific datasource requested
    if datasource_name:
        for ds in top:
            if datasource_name in (ds.get("caption", ""), ds.get("name", "")):
                return ds, ds.get("name", "")
        avail = [f"{ds.get('caption', '')} ({ds.get('name', '')})" for ds in top]
        raise ValueError(
            f"Datasource '{datasource_name}' not found. Available: {', '.join(avail)}"
        )

    # Auto-detect from datasource-dependencies and the rows/cols shelves
    deps = {d.get("datasource") for d in ws.findall(".//datasource-dependencies")}
    shelves = ""
    table = ws.find(".//table")
    if table is not None:
        for elem_name in ("rows", "cols"):
            elem = table.find(elem_name)
            if elem is not None and elem.text:
                shelves += elem.text
    used = [
        ds for ds in top if ds.get("name") in deps or f"[{ds.get('name')}]" in shelves
    ]

    # Most columns wins; max() keeps the first in workbook order on a tie
    best = max(used or top, key=lambda ds: len(ds.findall("column")))
    return best, best.get("name", "")


def _find_column_in_ds(
    ds: etree._Element, field_name: str, *, ignore_case: bool = False
) -> etree._Element | None:
    """Find a column element in a datasource by caption or name.

    Direct columns are searched before the other nested ones, never the copies
    of other datasources' fields in <datasource-dependencies>; only columns
    with a role count, which skips the raw columns of the connection.

    Returns:
        The column element, or None when no column matches.
    """
    wanted = field_name.lower() if ignore_case else field_name
    for col in ds.findall("column") + _own_columns(ds):
        if not col.get("role", ""):
            continue
        cap = col.get("caption", "")
        name = col.get("name", "").strip("[]")
        if ignore_case:
            cap, name = cap.lower(), name.lower()
        if wanted in (cap, name):
            return col
    return None


def _ref_matches_field(ds: etree._Element, column_ref: str, field_name: str) -> bool:
    """Tell whether a column reference of a filter or sort names a field.

    ``field_name`` is a caption or internal name, matched case-insensitively
    against the name before the type suffix of ``column_ref``, whatever the
    derivation and however many prefixes it has (``pcto:sum:name:qk``). A full
    ``prefix:name:suffix`` input matches only that exact form. The datasource
    part is never matched, neither in ``column_ref`` nor in a fully qualified
    ``field_name`` such as one copied from the workbook. A leading ``:``, as in
    Tableau's ``[:Measure Names]``, is not part of the name.

    Returns:
        True when ``column_ref`` refers to the field.
    """
    last = column_ref.rsplit("].[", 1)[-1].strip("[]").lstrip(":").lower()
    wanted = field_name.rsplit("].[", 1)[-1].strip("[] ").lstrip(":")
    if wanted.count(":") >= 2:
        return last == wanted.lower()
    col = _find_column_in_ds(ds, wanted, ignore_case=True)
    name = (col.get("name", "").strip("[]") if col is not None else wanted).lower()
    parts = last.split(":")
    return last == name or (len(parts) >= 3 and last.endswith(f":{name}:{parts[-1]}"))


# Tags of all sort elements in a worksheet's <view>
_SORT_TAGS: tuple[str, ...] = (
    "computed-sort",
    "manual-sort",
    "natural-sort",
    "alphabetic-sort",
    "sort",
)

# Tags that come before a new filter or sort in a worksheet's <view>
_VIEW_PRECEDING: tuple[str, ...] = (
    "datasources",
    "mapsources",
    "datasource-dependencies",
    "filter",
    *_SORT_TAGS,
)


def _insert_after_last(
    parent: etree._Element, elem: etree._Element, preceding: tuple[str, ...]
) -> etree._Element:
    """Insert ``elem`` after the last child of ``parent`` whose tag is in ``preceding``.

    With no such child, ``elem`` becomes the first child.

    Returns:
        The inserted element.
    """
    pos = 0
    for i, child in enumerate(parent):
        if child.tag in preceding:
            pos = i + 1
    parent.insert(pos, elem)
    return elem
