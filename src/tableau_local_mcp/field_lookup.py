"""Look up a field given as tool input and write what a sheet needs to use it.

References, column instances, dependencies.
"""

import copy
from collections.abc import Iterable
from typing import Any

from lxml import etree

from tableau_local_mcp.formula_text import (
    _chain_names,
    _escape_name,
    _is_name_chain,
    _qualifier_readings,
    _unbracket,
)
from tableau_local_mcp.xml_helpers import _field_candidates, _field_column
from tableau_local_mcp.xml_order import _insert_after_last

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
    Then the readings of ``prefix:name:suffix`` in reading order, each by internal name
    before caption. Never raises: the tooltip and set changes rely on a plain None.

    Returns:
        The info dict of ``_field_info``, or None when no column matches.
    """
    text = simple_name.strip()
    if not text:
        return None
    spellings = [text]
    if _is_name_chain(text) and len(_chain_names(text)) == 1:
        spellings.append(_unbracket(text))
    for by in ("caption", "internal"):
        for spelling in spellings:
            col = _match_column(ds_elem, spelling, by)
            if col is not None:
                return _field_info(col, ds_name)
    for reading in _qualifier_readings(text):
        for by in ("internal", "caption"):
            col = _match_column(ds_elem, reading.name, by)
            if col is not None:
                return _field_info(
                    col, ds_name, reading.prefixes, reading.suffix, reading.number
                )
    return None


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


def _field_info(
    col: etree._Element,
    ds_name: str,
    prefixes: tuple[str, ...] = (),
    suffix: str | None = None,
    number: str = "",
) -> dict[str, Any]:
    """Build the reference and column-instance metadata of a column.

    Without ``prefixes`` the prefix comes from the field: ``cnt`` for the table object
    (``datatype='table'``), ``usr`` for a calculated and ``sum`` for any other measure,
    ``none`` for a dimension; the suffix likewise (``qk``, ``ok`` or ``nk``). For a
    column named by a chain (the object-id column ``[a].[b]``) the qualifier goes into
    the last name, as Tableau writes it: ``[a].[cnt:b:qk]``.

    Returns:
        Dict with keys qualified_ref, qualified_name, column_elem, internal_name,
        prefixes, prefix, base_prefix, suffix, derivation, ci_type, number and explicit.
    """
    field = col if col.get("role") else _field_column(col)
    name = field.get("name", "")
    if field.get("datatype") == "table":
        default_prefix, default_suffix = "cnt", "qk"
    elif field.get("role", "dimension") == "measure":
        has_calc = field.find(".//calculation") is not None
        default_prefix, default_suffix = ("usr" if has_calc else "sum"), "qk"
    else:
        ordinal = field.get("type", "nominal") == "ordinal"
        default_prefix, default_suffix = "none", ("ok" if ordinal else "nk")
    used = prefixes or (default_prefix,)
    sfx = suffix or default_suffix
    names = _chain_names(name) if _is_name_chain(name) else []
    if len(names) < 2:
        names = [name]
    last = _escape_name(f"{':'.join(used)}:{_unbracket(names[-1])}:{sfx}")
    qualified_name = ".".join([*names[:-1], last])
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
    }


def _add_dependencies(
    view: etree._Element, ds: etree._Element, infos: Iterable[dict[str, Any]]
) -> None:
    """Add what the view needs to use the fields in ``infos`` (dicts of _resolve_field_full).

    Adds, only when missing: the datasource entry in <view><datasources>, the view's
    <datasource-dependencies datasource=…>, a copy of each field's <column> and its
    <column-instance>. Names are compared through ``get`` because they may hold
    apostrophes, which an XPath literal can't.
    """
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
    for info in infos:
        # The column's real name: internal_name may lack " (Custom SQL Query)"
        col_name = info["column_elem"].get("name", "")
        if col_name not in columns:
            deps.append(copy.deepcopy(info["column_elem"]))
            columns.add(col_name)
        qname = info["qualified_name"]
        if qname not in instances:
            ci = etree.SubElement(deps, "column-instance")
            ci.set("column", col_name)
            ci.set("derivation", info["derivation"])
            ci.set("name", qname)
            ci.set("pivot", "key")
            ci.set("type", info["ci_type"])
            instances.add(qname)


def _remove_same_field_filters(
    view: etree._Element, column_ref: str
) -> list[etree._Element]:
    """Remove filters on the same datasource and prefix:name as column_ref, any suffix.

    A new filter replaces an old one on the same field and derivation, so a
    ``none:`` filter goes whatever its suffix, while date-part filters on the
    same field (``yr:``, ``mn:`` ...) stay.

    Returns:
        The removed ``<filter>`` elements, so callers can remove their filter
        boxes and name the sheets that share them.
    """

    def key(ref: str) -> str:
        return ref.rsplit(":", 1)[0] if ref.count(":") >= 2 else ref

    wanted = key(column_ref)
    removed: list[etree._Element] = []
    for filt in view.findall("filter"):
        if key(filt.get("column", "")) == wanted:
            view.remove(filt)
            removed.append(filt)
    return removed
