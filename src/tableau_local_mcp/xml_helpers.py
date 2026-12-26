"""Shared helpers for finding and inserting elements in workbook XML."""

from typing import Any

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure


def _find_datasource(
    tree: etree._ElementTree, datasource_name: str | None
) -> tuple[etree._Element, str]:
    """Find a datasource element by name.

    If name is None and there's exactly one non-Parameters datasource, it is
    returned automatically.

    Returns:
        (datasource_element, datasource_caption_or_name).

    Raises:
        ToolFailure: If the workbook has no datasources, the name is missing or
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
        raise ToolFailure("No datasources found in this workbook.")

    if datasource_name is None:
        if len(real_ds) == 1:
            ds = real_ds[0]
            return ds, ds.get("caption", ds.get("name", "unknown"))
        names = [ds.get("caption", ds.get("name", "?")) for ds in real_ds]
        raise ToolFailure(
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
        raise ToolFailure(
            f"Multiple datasources found with caption '{datasource_name}'. "
            f"Please disambiguate by using the internal name instead. "
            f"Matches: {', '.join(names)}"
        )

    names = [ds.get("caption", ds.get("name", "?")) for ds in real_ds]
    raise ToolFailure(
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


def _unbracket(name: str) -> str:
    """Remove one outer bracket pair from a column name and unescape its ``]]``.

    Returns:
        ``[Size [cm]]]`` as ``Size [cm]``; a name without outer brackets unchanged.
    """
    if len(name) >= 2 and name[0] == "[" and name[-1] == "]":
        return name[1:-1].replace("]]", "]")
    return name


def _dimension_type(datatype: str) -> str:
    """Return the type Tableau gives a dimension of this datatype.

    Returns:
        ``"ordinal"`` for dates and numbers, ``"nominal"`` for everything else.
    """
    return (
        "ordinal" if datatype in ("date", "datetime", "real", "integer") else "nominal"
    )


def _field_column(raw: etree._Element) -> etree._Element:
    """Return a new, detached <column> for a column without a role (a raw connection column).

    Returns:
        The column with role and type from the datatype; ``raw`` stays unchanged.
    """
    datatype = raw.get("datatype", "string")
    measure = datatype in ("real", "integer")
    role = "measure" if measure else "dimension"
    col_type = "quantitative" if measure else _dimension_type(datatype)
    name = "[" + raw.get("name", "").replace("]", "]]") + "]"
    attrib = {"datatype": datatype, "name": name, "role": role, "type": col_type}
    return etree.Element("column", attrib)


def _field_candidates(ds: etree._Element) -> list[etree._Element]:
    """Return the columns the field lookups search: those with a role, then the raw ones.

    Returns:
        Direct, then nested own columns (no <datasource-dependencies> copies), in that order.
    """
    cols = ds.findall("column") + _own_columns(ds)
    return [c for c in cols if c.get("role")] + [c for c in cols if not c.get("role")]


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
        ToolFailure: If the name is blank or another sheet has it.
    """
    clean = name.strip()
    if not clean:
        raise ToolFailure("A name can't be blank.")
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
        raise ToolFailure(f"A {kind} named '{existing}' already exists.")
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


def _check_formula(formula: str) -> None:
    r"""Refuse a formula with a character XML can't hold (control characters other than tab, LF, CR).

    Raises:
        ToolFailure: Naming the character as \uXXXX and its position.
    """
    for i, ch in enumerate(formula):
        if ord(ch) < 0x20 and ch not in "\t\n\r":
            raise ToolFailure(
                f"The formula holds the control character \\u{ord(ch):04x} at "
                f"position {i + 1}; XML can't store it. A regex \\b escaped only "
                "once in JSON arrives as a backspace (\\u0008): write \\\\b in JSON."
            )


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

    explicit_prefix: str | None = None
    explicit_suffix: str | None = None
    # An explicit prefix:name:suffix, e.g. qr:Order Date:ok
    parts = clean.split(":")
    if len(parts) == 3:
        explicit_prefix, clean, explicit_suffix = parts
    # Matched without " (Custom SQL Query)"
    clean = clean.replace(" (Custom SQL Query)", "")

    # Columns with a role first, then the raw connection columns (matched by their
    # name as it stands and replaced by a complete new column)
    columns = _field_candidates(ds_elem)

    # Search: caption first, then internal name
    for match_by in ("caption", "internal"):
        for col in columns:
            caption = col.get("caption", "").replace(" (Custom SQL Query)", "")
            name = col.get("name", "")
            internal = (name.strip("[]") if col.get("role") else name).replace(
                " (Custom SQL Query)", ""
            )

            if match_by == "caption" and caption.lower() != clean.lower():
                continue
            if match_by == "internal" and internal.lower() != clean.lower():
                continue

            field = col if col.get("role") else _field_column(col)
            name = field.get("name", "")
            has_calc = field.find(".//calculation") is not None

            # Qualifier from the role and type, unless given explicitly
            prefix, suffix = explicit_prefix, explicit_suffix
            if not prefix or not suffix:
                if field.get("role", "dimension") == "measure":
                    prefix = prefix or ("usr" if has_calc else "sum")
                    suffix = suffix or "qk"
                else:
                    ordinal = field.get("type", "nominal") == "ordinal"
                    prefix = prefix or "none"
                    suffix = suffix or ("ok" if ordinal else "nk")

            qualified_name = f"[{prefix}:{name.strip('[]')}:{suffix}]"
            return {
                "qualified_ref": f"[{ds_name}].{qualified_name}",
                "qualified_name": qualified_name,
                "column_elem": field,
                "internal_name": internal,
                "prefix": prefix,
                "suffix": suffix,
                "derivation": _PREFIX_TO_DERIVATION.get(prefix, "None"),
                "ci_type": {"qk": "quantitative", "ok": "ordinal"}.get(
                    suffix, "nominal"
                ),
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
        ToolFailure: If the workbook has no datasources, or datasource_name
            matches none of them.
    """
    # All top-level datasources, in workbook order
    top = [
        ds
        for ds in root.findall("./datasources/datasource")
        if ds.get("name", "") != "Parameters"
    ]

    if not top:
        raise ToolFailure("No datasources found in this workbook.")

    # If specific datasource requested
    if datasource_name:
        for ds in top:
            if datasource_name in (ds.get("caption", ""), ds.get("name", "")):
                return ds, ds.get("name", "")
        avail = [f"{ds.get('caption', '')} ({ds.get('name', '')})" for ds in top]
        raise ToolFailure(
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

    Columns with a role are searched first (direct before nested), then the raw
    columns of the connection, matched by their name as it stands; never the
    copies of other datasources' fields in <datasource-dependencies>.

    Returns:
        The column element; for a raw match a new, detached column with role and
        type (see ``_field_column``). None when no column matches or the name is blank.
    """
    wanted = field_name.lower() if ignore_case else field_name
    if not wanted:
        return None
    for col in _field_candidates(ds):
        cap = col.get("caption", "")
        name = col.get("name", "")
        if col.get("role"):
            name = _unbracket(name)
        if ignore_case:
            cap, name = cap.lower(), name.lower()
        if wanted in (cap, name):
            return col if col.get("role") else _field_column(col)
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
