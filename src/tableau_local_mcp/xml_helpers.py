"""Shared helpers for finding and inserting elements in workbook XML."""

from itertools import accumulate, groupby
from operator import itemgetter

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.formula_text import (
    _CHAIN_RE,
    _escape_name,
    _split_chain,
    _unbracket,
)

# Fields Tableau gives an axis though their stored name has no "qk"
_AXIS_NAMES = ("[Multiple Values]", "[Latitude (generated)]", "[Longitude (generated)]")


def _ref_parts(field: str) -> tuple[str, str]:
    """Split a field ref into its datasource name and bare instance.

    Returns:
        ``[ds].[none:R:nk]`` as ``("ds", "[none:R:nk]")``; ``("", field)`` for a ref
        that is no chain of two names.
    """
    split = _split_chain(field)
    if split is None:
        return "", field
    return _unbracket(split[0]), split[1]


def _is_continuous(table: etree._Element, field: str) -> bool:
    """Whether a field on the sheet is continuous.

    The field's column-instance, else its <column> copy, in the sheet's
    <datasource-dependencies> of the ref's datasource decides: continuous when its
    ``type`` is 'quantitative'. Without either, a 'qk' part after the field name
    decides (``sum:A:qk``, ``pcto:sum:A:qk:2``).

    Returns:
        True for a continuous field.
    """
    ds_name, instance = _ref_parts(field)
    deps = [
        d
        for d in table.findall("view/datasource-dependencies")
        if d.get("datasource") == ds_name
    ]
    for tag in ("column-instance", "column"):
        for dep in deps:
            for elem in dep.findall(tag):
                if elem.get("name") == instance:
                    return elem.get("type") == "quantitative"
    parts = _unbracket(instance).split(":")
    return len(parts) >= 3 and "qk" in parts[2:]


# Prefixes of aggregated column instances; date truncations (tdy, tyr, …) are not in it
_AGGREGATIONS = frozenset(
    {"sum", "avg", "min", "max", "cnt", "ctd", "med", "usr", "attr"}
)


def _is_aggregated_ref(ref: str) -> bool:
    """Whether a column-instance ref such as ``[ds].[sum:Amount:qk]`` is aggregated.

    Aggregated: the prefix is in ``_AGGREGATIONS``, or the ref is a table calculation
    over such an aggregation (more than three colon parts, the second in
    ``_AGGREGATIONS``), and it has a 'qk' part. A continuous date (``tdy:Date:qk``),
    a dimension (``none:Product:nk``) and ``[Multiple Values]`` are not aggregated.

    Returns:
        True for an aggregated ref.
    """
    parts = ref.rsplit("].[", 1)[-1].strip("[]").split(":")
    if len(parts) < 3 or "qk" not in parts[2:]:
        return False
    return parts[0] in _AGGREGATIONS or (len(parts) > 3 and parts[1] in _AGGREGATIONS)


# A normal reply of the list tool, a failure of the remove and modify tools.
_NO_PARAMETERS = "No parameters found in this workbook."


def _parameter_column(
    root: etree._Element, param_name: str
) -> tuple[etree._Element, etree._Element]:
    """Find a parameter by caption or name, ignoring case.

    Returns:
        The Parameters datasource and the parameter's column.

    Raises:
        ToolFailure: If the workbook has no parameters or none of that name; the
            message lists the parameters there are.
    """
    params_ds = root.find(".//datasource[@name='Parameters']")
    if params_ds is None:
        raise ToolFailure(_NO_PARAMETERS)
    for col in params_ds.findall("column"):
        if col.get("caption", col.get("name", "")).lower() == param_name.lower():
            return params_ds, col
    available = [
        col.get("caption", col.get("name", "?")) for col in params_ds.findall("column")
    ]
    raise ToolFailure(
        f"Parameter '{param_name}' not found. Available: {', '.join(available)}"
    )


def _pick_datasource(
    root: etree._Element, datasource_name: str | None
) -> etree._Element:
    """Pick the datasource by name or caption, or the only one when no name is given.

    Returns:
        The ``<datasource>`` element.

    Raises:
        ToolFailure: If there is no datasource, the name is not found, or several
            datasources exist and no name is given; the message lists them.
    """
    datasources = [
        ds
        for ds in root.findall("./datasources/datasource")
        if ds.get("name", "") != "Parameters"
    ]
    if not datasources:
        raise ToolFailure("No datasources found in workbook.")
    names = [f"{ds.get('caption', '')} ({ds.get('name', '')})" for ds in datasources]

    if datasource_name:
        for ds in datasources:
            if (
                ds.get("name") == datasource_name
                or ds.get("caption") == datasource_name
            ):
                return ds
        raise ToolFailure(f"Datasource not found. Available: {', '.join(names)}")
    if len(datasources) == 1:
        return datasources[0]
    raise ToolFailure(
        "Multiple datasources. Please specify data_source_name. "
        f"Available: {', '.join(names)}"
    )


def _ds_label(ds: etree._Element) -> str:
    """Return the caption of a datasource, or its internal name when it has none.

    Returns:
        The name a reply shows for the datasource.
    """
    return ds.get("caption", "") or ds.get("name", "")


def _named_ds(root: etree._Element, ds_name: str) -> etree._Element | None:
    """Return the top-level datasource of that internal name, or None.

    Returns:
        The ``<datasource>`` element, or None.
    """
    return next(
        (
            d
            for d in root.findall("./datasources/datasource")
            if d.get("name") == ds_name
        ),
        None,
    )


def _ref_datasource(root: etree._Element, part: str, ref: str) -> etree._Element:
    """Find the datasource the first part of a reference chain names.

    Matched by exact internal name, or by a caption that exactly one datasource has.

    Returns:
        The top-level datasource element.

    Raises:
        ToolFailure: If no datasource or several by caption match.
    """
    wanted = _unbracket(part)
    all_ds = root.findall("./datasources/datasource")
    for ds in all_ds:
        if ds.get("name") == wanted:
            return ds
    by_caption = [ds for ds in all_ds if ds.get("caption") == wanted]
    if len(by_caption) == 1:
        return by_caption[0]
    if by_caption:
        names = ", ".join(_escape_name(ds.get("name", "")) for ds in by_caption)
        raise ToolFailure(
            f"{part} in {ref} matches several datasources: {names}. "
            "Use the internal name."
        )
    raise ToolFailure(f"Unknown datasource {part} in {ref}.")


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
            f"Multiple datasources found. Please specify data_source_name. "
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
    name = _escape_name(raw.get("name", ""))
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


def _build_shelf(
    fields: list[tuple[str, bool]],
    current: str = "",
    table: etree._Element | None = None,
) -> str:
    """Join (ref, has_axis) pairs as Tableau writes a shelf.

    Neighbouring fields with an axis (continuous fields) are joined with " + ", one axis
    each; every other field is nested with " / ". The order is kept. A single term is
    written as it is: a, (a + b), (d / (a + b)).

    With ``current`` (the stored shelf text) only its end changes: leading fields with an
    axis join its last field when that has one (``_is_continuous`` on ``table``, without
    one on the ``qk`` suffix alone, or one of ``_AXIS_NAMES``); the rest is nested after
    the shelf. The shelf text is never split on " / " or " + ", so field names holding
    them are safe.

    Returns:
        The shelf text; "" for no fields, so callers can clear the shelf with ``or None``.
    """
    if current:
        n = next((i for i, (_, axis) in enumerate(fields) if not axis), len(fields))
        last = [None, *_CHAIN_RE.finditer(current)][-1]
        if (
            n
            and last is not None
            and (
                last[0].endswith(_AXIS_NAMES)
                # Without a table the "qk" suffix of the stored field still decides
                or _is_continuous(
                    etree.Element("table") if table is None else table, last[0]
                )
            )
        ):
            joined = last[0] + " + " + " + ".join(ref for ref, _ in fields[:n])
            head, tail = current[: last.start()], current[last.end() :]
            if not head.rstrip().endswith("+"):
                joined = f"({joined})"
            current, fields = head + joined + tail, fields[n:]
        if not fields:
            return current
        # Wrap unless one field or one bracket closing at the end; names don't count
        bare = _CHAIN_RE.sub("x", current)
        if 0 in list(accumulate((c == "(") - (c == ")") for c in bare))[:-1]:
            current = f"({current})"
        return _build_shelf([(current, False), *fields])
    terms: list[str] = []
    for has_axis, group in groupby(fields, key=itemgetter(1)):
        refs = [ref for ref, _ in group]
        if has_axis and len(refs) > 1:
            terms.append("(" + " + ".join(refs) + ")")
        else:
            terms.extend(refs)
    if not terms:
        return ""
    if len(terms) == 1:
        return terms[0]
    return "(" + " / ".join(terms) + ")"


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


def _field_caption(root: etree._Element, ref: str) -> str:
    """Name the field of a column reference such as ``[federated.x].[none:Region:nk]``.

    The column is looked up in the top-level datasource the reference names; a set
    (a ``<group>`` of the datasource, which ``_find_column_in_ds`` doesn't find) by
    its name. A reference without a field name, such as
    ``[federated.x].[:Measure Names]``, is never looked up, since an empty name would
    match an unrelated column.

    Returns:
        The column's or set's caption, else the field name; ``ref`` itself when the
        datasource or field isn't found.
    """
    ds_part, _, col_part = ref.partition("].[")
    ds = _named_ds(root, ds_part.lstrip("["))
    parts = col_part.strip("[]").split(":")
    name = ":".join(parts[1:-1]) if len(parts) >= 3 else parts[0]
    if ds is None or not name:
        return ref
    col = _find_column_in_ds(ds, name)
    if col is not None:
        return col.get("caption") or name
    group = next(
        (g for g in ds.findall("group") if _unbracket(g.get("name", "")) == name),
        None,
    )
    if group is not None:
        return group.get("caption") or name
    return ref
