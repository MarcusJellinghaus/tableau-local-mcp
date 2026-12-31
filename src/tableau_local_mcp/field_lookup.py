"""Look up a field given as tool input and write what a sheet needs to use it.

References, column instances, dependencies.
"""

import copy
from collections.abc import Callable, Iterable
from typing import Any

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.formula_text import (
    _chain_names,
    _escape_name,
    _is_aggregate,
    _is_name_chain,
    _qualifier_readings,
    _short_ref,
    _unbracket,
)
from tableau_local_mcp.xml_helpers import _field_candidates, _field_column
from tableau_local_mcp.xml_order import _insert_after_last

_USER = "{http://www.tableausoftware.com/xml/user}"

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
    "io": "InOut",
}

# Tags that come before a new <datasource-dependencies> in a worksheet's <view>
_DEPS_PRECEDING: tuple[str, ...] = (
    "datasources",
    "mapsources",
    "datasource-dependencies",
)


def _resolve_field_full(
    simple_name: str, ds_elem: etree._Element, ds_name: str
) -> dict[str, Any] | None:
    """Resolve a field name to qualified ref plus column/column-instance metadata.

    First as a plain field: the caption pass over the text as given and, when it is
    exactly one bracketed name, without its brackets, then the internal-name pass over
    both, so ``[Cost]`` finds the same field as ``Cost``. An exact name wins over a
    reading as ``prefix:name:suffix``, because a field's own name can look like one.
    Then the same passes over the sets, so a plain name means the field when a set has
    the same name. Then the readings of ``prefix:name:suffix`` in reading order, each by
    internal name before caption: base prefix ``io`` matches sets only, every other
    prefix columns only. Never raises: the tooltip and set changes rely on a plain None.

    Returns:
        The info dict of ``_field_info``, or None when no column or set matches.
    """
    text = simple_name.strip()
    if not text:
        return None
    spellings = [text]
    if _is_name_chain(text) and len(_chain_names(text)) == 1:
        spellings.append(_unbracket(text))
    for match in (_match_column, _match_set):
        for by in ("caption", "internal"):
            for spelling in spellings:
                found = match(ds_elem, spelling, by)
                if found is not None:
                    return _field_info(found, ds_name)
    for reading in _qualifier_readings(text):
        match = _match_set if reading.prefixes[-1] == "io" else _match_column
        for by in ("internal", "caption"):
            found = match(ds_elem, reading.name, by)
            if found is not None:
                return _field_info(
                    found, ds_name, reading.prefixes, reading.suffix, reading.number
                )
    return None


def _sets(ds: etree._Element) -> list[etree._Element]:
    """Return the sets of a datasource: its groups built as filter groups.

    Returns:
        The ``<group user:ui-builder='filter-group'>`` children, in file order.
    """
    return [
        g for g in ds.findall("group") if g.get(_USER + "ui-builder") == "filter-group"
    ]


def _match_set(ds: etree._Element, text: str, by: str) -> etree._Element | None:
    """Find a set by caption or by internal name without brackets, ignoring case.

    Returns:
        The first matching set group, or None.
    """
    wanted = text.lower()
    for group in _sets(ds):
        if by == "caption":
            name = group.get("caption", "")
        else:
            name = _unbracket(group.get("name", ""))
        if name and name.lower() == wanted:
            return group
    return None


def _find_set(ds: etree._Element, name: str) -> etree._Element | None:
    """Find a set by caption, else by internal name without brackets, ignoring case.

    Returns:
        The matching set group, or None.
    """
    found = _match_set(ds, name, "caption")
    return found if found is not None else _match_set(ds, name, "internal")


def _match_column(ds: etree._Element, text: str, by: str) -> etree._Element | None:
    """Find the first field candidate whose caption or internal name is ``text``.

    Case and `` (Custom SQL Query)`` are ignored. With ``by="internal"`` a name matches
    as stored (``[a].[b]``), unbracketed (columns with a role) or as it stands (raw
    connection columns).

    Returns:
        The matching column as stored, or None.
    """
    wanted = _sql_free(text).lower()
    for col in _field_candidates(ds):
        if by == "caption":
            names = [col.get("caption", "")]
        else:
            stored = col.get("name", "")
            names = [stored, _unbracket(stored)] if col.get("role") else [stored]
        if any(n and _sql_free(n).lower() == wanted for n in names):
            return col
    return None


def _sql_free(name: str) -> str:
    """Drop the `` (Custom SQL Query)`` Tableau appends to columns of a custom SQL query.

    Returns:
        The name without that text.
    """
    return name.replace(" (Custom SQL Query)", "")


def _is_aggregated(col: etree._Element, seen: frozenset[str] = frozenset()) -> bool:
    """Tell whether a field's formula is aggregated, so Tableau writes it with ``usr:``.

    Only a Tableau formula (``<calculation class='tableau'>``) can be. A reference to a
    field of the column's own datasource, one name such as ``[Calculation_1]``, counts as
    aggregated when that field is; ``seen`` holds the names on the way there, so a
    formula that refers to itself ends. A column without a datasource is judged by its
    own formula, and a reference to another datasource never counts.

    Returns:
        True for an aggregated formula, False otherwise.
    """
    calc = col.find("calculation")
    if calc is None or calc.get("class") != "tableau":
        return False
    ds = next(col.iterancestors("datasource"), None)

    def aggregated_ref(ref: str) -> bool:
        if ds is None or ref in seen or len(_chain_names(ref)) != 1:
            return False
        other = next((c for c in ds.findall("column") if c.get("name") == ref), None)
        return other is not None and _is_aggregated(other, seen | {ref})

    return _is_aggregate(calc.get("formula", ""), aggregated_ref)


def _measure_prefix(col: etree._Element) -> str:
    """Return the prefix a measure gets on a sheet when none is given.

    Returns:
        ``usr`` for an aggregated formula, which Tableau takes as it is; ``sum`` for a
        number; ``ctd`` (count distinct) for any other measure, which can't be summed.
    """
    if _is_aggregated(col):
        return "usr"
    return "sum" if col.get("datatype") in ("real", "integer") else "ctd"


def _field_info(
    col: etree._Element,
    ds_name: str,
    prefixes: tuple[str, ...] = (),
    suffix: str | None = None,
    number: str = "",
) -> dict[str, Any]:
    """Build the reference and column-instance metadata of a column.

    Without ``prefixes`` the prefix comes from the field: ``cnt`` for the table object
    (``datatype='table'``), ``_measure_prefix`` for a measure, ``usr`` for a dimension
    with an aggregated formula, ``none`` for any other dimension; the suffix likewise
    (``qk``, ``ok`` or ``nk``). A given base prefix
    (the last one) that doesn't fit the field is corrected, the outer table-calc
    prefixes stay: an aggregated field always gets ``usr``, and ``usr`` on any other
    field becomes the field's default, because Tableau shows a broken sheet for both.
    For a column named by a chain (the object-id column ``[a].[b]``) the qualifier goes
    into the last name, as Tableau writes it: ``[a].[cnt:b:qk]``. A set (``<group>``)
    is always written ``[io:<set>:nk]`` and a group always ``[<group>]``, as Tableau
    writes them on a sheet.

    Returns:
        Dict with keys qualified_ref, qualified_name, column_elem, internal_name,
        prefixes, prefix, base_prefix, suffix, derivation, ci_type, number, explicit,
        note and typed_name. ``note`` tells about a corrected prefix and
        ``typed_name`` holds the qualified name as typed; both are "" without a
        correction.
    """
    if col.tag == "group":
        return _set_info(col, ds_name, number, explicit=bool(prefixes))
    if _is_group(col):
        return _group_info(col, ds_name, prefixes, suffix, number)
    field = col if col.get("role") else _field_column(col)
    name = field.get("name", "")
    table = field.get("datatype") == "table"
    if table:
        default_prefix, default_suffix = "cnt", "qk"
    elif field.get("role", "dimension") == "measure":
        default_prefix, default_suffix = _measure_prefix(field), "qk"
    else:
        ordinal = field.get("type", "nominal") == "ordinal"
        default_prefix = "usr" if _is_aggregated(field) else "none"
        default_suffix = "ok" if ordinal else "nk"
    used = prefixes or (default_prefix,)
    typed: tuple[str, ...] = ()
    if prefixes and not table:
        aggregated = _is_aggregated(field)
        if aggregated != (used[-1] == "usr"):
            typed = used
            used = (*used[:-1], "usr" if aggregated else default_prefix)
    sfx = suffix or default_suffix
    names = _chain_names(name) if _is_name_chain(name) else []
    if len(names) < 2:
        names = [name]

    def qualified(chosen: tuple[str, ...]) -> str:
        last = _escape_name(f"{':'.join(chosen)}:{_unbracket(names[-1])}:{sfx}")
        return ".".join([*names[:-1], last])

    qualified_name = qualified(used)
    typed_name = qualified(typed) if typed else ""
    note = ""
    if typed:
        label = field.get("caption") or _unbracket(name)
        why = "is already aggregated" if used[-1] == "usr" else "is calculated per row"
        note = (
            f"Wrote {_short_ref(qualified_name)}, not {_short_ref(typed_name)}: "
            f"'{label}' {why}."
        )
    return {
        "qualified_ref": f"{_escape_name(ds_name)}.{qualified_name}",
        "qualified_name": qualified_name,
        "column_elem": field,
        "internal_name": _unbracket(name),
        "prefixes": used,
        "prefix": used[0],
        "base_prefix": used[-1],
        "suffix": sfx,
        "derivation": _PREFIX_TO_DERIVATION.get(used[-1], "None"),
        "ci_type": {"qk": "quantitative", "ok": "ordinal"}.get(sfx, "nominal"),
        "number": number,
        "explicit": bool(prefixes),
        "note": note,
        "typed_name": typed_name,
    }


def _set_info(
    group: etree._Element, ds_name: str, number: str, *, explicit: bool
) -> dict[str, Any]:
    """Build the info of a set on a sheet: ``[io:<set>:nk]``, derivation ``InOut``.

    Returns:
        A dict with the keys of ``_field_info``; ``column_elem`` is the set's group.
    """
    name = group.get("name", "")
    qualified_name = _escape_name(f"io:{_unbracket(name)}:nk")
    return {
        "qualified_ref": f"{_escape_name(ds_name)}.{qualified_name}",
        "qualified_name": qualified_name,
        "column_elem": group,
        "internal_name": _unbracket(name),
        "prefixes": ("io",),
        "prefix": "io",
        "base_prefix": "io",
        "suffix": "nk",
        "derivation": "InOut",
        "ci_type": "nominal",
        "number": number,
        "explicit": explicit,
        "note": "",
        "typed_name": "",
    }


def _is_group(col: etree._Element) -> bool:
    """Tell whether a column is a group: its calculation has class 'categorical-bin'.

    Returns:
        True for a group column, False otherwise.
    """
    calc = col.find("calculation")
    return (
        col.tag == "column"
        and calc is not None
        and (calc.get("class") == "categorical-bin")
    )


def _group_info(
    col: etree._Element,
    ds_name: str,
    prefixes: tuple[str, ...],
    suffix: str | None,
    number: str,
) -> dict[str, Any]:
    """Build the info of a group on a sheet: the direct ``[<group>]``, whatever was typed.

    Tableau shows a broken sheet for ``[none:<group>:nk]``. The prefix keys keep a
    dimension's values, so the prefix checks accept a group; ``typed_name`` keeps a
    typed prefixed form, so the remove tools still find old filters and sorts.

    Returns:
        A dict with the keys of ``_field_info``; ``column_elem`` is the group's column.
    """
    name = col.get("name", "")
    typed_name = ""
    if prefixes:
        typed_name = _escape_name(
            f"{':'.join(prefixes)}:{_unbracket(name)}:{suffix or 'nk'}"
        )
    return {
        "qualified_ref": f"{_escape_name(ds_name)}.{name}",
        "qualified_name": name,
        "column_elem": col,
        "internal_name": _unbracket(name),
        "prefixes": ("none",),
        "prefix": "none",
        "base_prefix": "none",
        "suffix": "nk",
        "derivation": "None",
        "ci_type": "nominal",
        "number": number,
        "explicit": bool(prefixes),
        "note": "",
        "typed_name": typed_name,
    }


def _grouped_column(ds: etree._Element, group: etree._Element) -> etree._Element | None:
    """Find the column a group is built on, by its stored name.

    Returns:
        The field's column as a sheet copies it (a raw connection column through
        ``_field_column``), or None when the datasource has no such field.
    """
    calc = group.find("calculation")
    wanted = calc.get("column", "") if calc is not None else ""
    for col in _field_candidates(ds):
        field = col if col.get("role") else _field_column(col)
        if wanted and field.get("name") == wanted:
            return field
    return None


def _check_sheet_fields(infos: Iterable[dict[str, Any]]) -> list[str]:
    """Check fields a tool writes into a sheet and collect what the reply says about them.

    A hidden field is refused: Tableau shows a broken sheet for it. Only the field
    itself counts, so a hidden source field never blocks a set, group or bin.

    Returns:
        The non-empty ``note`` of each info (dicts of ``_field_info``), each once, in
        input order.

    Raises:
        ToolFailure: If a field is hidden; the message names it and how to unhide it.
    """
    fields = list(infos)
    for info in fields:
        col = info["column_elem"]
        if col.get("hidden") == "true":
            label = col.get("caption") or _unbracket(col.get("name", ""))
            raise ToolFailure(
                f"'{label}' is hidden, and a sheet can't use a hidden field. "
                "Unhide it first with modify_field (hidden=false)."
            )
    notes: list[str] = []
    for info in fields:
        note = str(info.get("note", ""))
        if note and note not in notes:
            notes.append(note)
    return notes


def _add_dependencies(
    view: etree._Element, ds: etree._Element, infos: Iterable[dict[str, Any]]
) -> list[str]:
    """Add what the view needs to use the fields in ``infos`` (dicts of _resolve_field_full).

    Adds, only when missing: the datasource entry in <view><datasources>, the view's
    <datasource-dependencies datasource=…>, a copy of each field's <column> (none for a
    set's <group>) and its <column-instance>. A group gets its <column> and that of
    the field it is built on, and no <column-instance>: a sheet refers to it
    directly. Names are compared through ``get`` because they may hold apostrophes,
    which an XPath literal can't. The fields go through ``_check_sheet_fields``
    first; the copy of a group's field doesn't, so a hidden one never blocks it.

    Returns:
        The notes of ``_check_sheet_fields``, for the tool's reply.
    """
    fields = list(infos)
    notes = _check_sheet_fields(fields)
    ds_name = ds.get("name", "")
    dss = view.find("datasources")
    if dss is None:
        dss = etree.Element("datasources")
        view.insert(0, dss)
    if not any(d.get("name") == ds_name for d in dss.findall("datasource")):
        ds_ref = etree.SubElement(dss, "datasource")
        ds_ref.set("caption", ds.get("caption", ds_name))
        ds_ref.set("name", ds_name)

    deps = next(
        (
            d
            for d in view.findall("datasource-dependencies")
            if d.get("datasource") == ds_name
        ),
        None,
    )
    if deps is None:
        deps = etree.Element("datasource-dependencies")
        deps.set("datasource", ds_name)
        _insert_after_last(view, deps, _DEPS_PRECEDING)

    columns = {c.get("name") for c in deps.findall("column")}
    instances = {c.get("name") for c in deps.findall("column-instance")}
    for info in fields:
        col = info["column_elem"]
        # The column's real name: internal_name may lack " (Custom SQL Query)"
        col_name = col.get("name", "")
        # A set gets only its column instance, the form Tableau opens
        copies = [col] if col.tag == "column" else []
        group = _is_group(col)
        if group:
            # Tableau reads a group's members through the field it is built on
            grouped = _grouped_column(ds, col)
            copies += [grouped] if grouped is not None else []
        for column in copies:
            if column.get("name") not in columns:
                deps.append(copy.deepcopy(column))
                columns.add(column.get("name"))
        # A group is referred to directly, without column instance
        if group:
            continue
        qname = info["qualified_name"]
        if qname not in instances:
            ci = etree.SubElement(deps, "column-instance")
            ci.set("column", col_name)
            ci.set("derivation", info["derivation"])
            ci.set("name", qname)
            ci.set("pivot", "key")
            ci.set("type", info["ci_type"])
            instances.add(qname)
    return notes


def _legacy_ref(info: dict[str, Any]) -> str:
    """Return the ref older versions wrote for a calculated field with the wrong prefix.

    They gave every calculated measure the base prefix ``usr`` and every calculated
    dimension ``none``. Tableau shows a broken sheet for ``usr:`` on a per-row measure
    and for ``none:`` on an aggregated dimension; a new sort or filter on the field
    replaces such an entry.

    Returns:
        The field's qualified ref with that old base prefix, or "" when the field is no
        calculated column or the old prefix is the one its own ref has.
    """
    col = info["column_elem"]
    if col.tag != "column" or col.find(".//calculation") is None:
        return ""
    if col.get("role") == "measure":
        old = "usr"
    elif _is_aggregated(col):
        old = "none"
    else:
        return ""
    prefixes = (*info["prefixes"][:-1], old)
    # _field_info corrects a prefix that doesn't fit and keeps the typed form
    typed = str(_field_info(col, "", prefixes, info["suffix"])["typed_name"])
    if not typed:
        return ""
    ds_part = str(info["qualified_ref"])[: -len(str(info["qualified_name"]))]
    return ds_part + typed


def _same_field(column_ref: str, *, legacy_ref: str = "") -> Callable[[str], bool]:
    """Tell which stored refs name the same datasource and prefix:name as column_ref.

    The suffix doesn't count, so a ``none:`` ref matches whatever its suffix, while
    date parts of the same field (``yr:``, ``mn:`` ...) don't match each other. A
    direct reference ``[ds].[X]`` is the same field as ``[ds].[none:X:<suffix>]``, so
    a group's ref matches one written ``[none:<group>:nk]``, a form Tableau shows as a
    broken sheet. A ref matching ``legacy_ref`` (``_legacy_ref``) counts too, for the
    same reason.

    Returns:
        A test that takes a stored ref and returns True when it names that field.
    """

    def key(ref: str) -> str:
        base = ref.rsplit(":", 1)[0] if ref.count(":") >= 2 else ref[:-1]
        return base.replace("].[none:", "].[", 1)

    wanted = {key(ref) for ref in (column_ref, legacy_ref) if ref}
    return lambda ref: key(ref) in wanted


def _remove_same_field_filters(
    view: etree._Element, column_ref: str, *, legacy_ref: str = ""
) -> list[etree._Element]:
    """Remove the filters on the same field and derivation as column_ref (``_same_field``).

    A new filter replaces an old one on the same field and derivation, also one in a
    form Tableau shows as a broken sheet.

    Returns:
        The removed ``<filter>`` elements, so callers can remove their filter
        boxes and name the sheets that share them.
    """
    same = _same_field(column_ref, legacy_ref=legacy_ref)
    removed: list[etree._Element] = []
    for filt in view.findall("filter"):
        if same(filt.get("column", "")):
            view.remove(filt)
            removed.append(filt)
    return removed
