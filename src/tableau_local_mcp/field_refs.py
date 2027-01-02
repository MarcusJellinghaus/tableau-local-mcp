"""Field references given as tool input: split off the datasource they name and check it.

A field may come as ``Amount``, ``sum:Amount:qk`` or in the long form a reply shows,
``[federated.a].[sum:Amount:qk]``. These helpers split the datasource off, look the field
up in one datasource and leave the rule which datasource is allowed to the caller.
"""

import re
from collections.abc import Callable, Collection, Mapping
from typing import Any

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.field_lookup import (
    _PREFIX_TO_DERIVATION,
    _field_info,
    _is_aggregated,
    _is_group,
    _resolve_field_full,
)
from tableau_local_mcp.formula_text import (
    _chain_names,
    _escape_name,
    _is_name_chain,
    _qualifier_readings,
    _short_ref,
    _split_chain,
    _unbracket,
)
from tableau_local_mcp.xml_helpers import _ds_label, _ref_datasource

# The prefixes Tableau writes in front of the base prefix for its table calculation
# types (Tableau Help, "Quick table calculations" and "Table calculation types"):
# percent of total, percent difference, difference, running total, moving
# calculation, rank by its tie mode, percentile. Only modify_shelves accepts them.
_TABLE_CALC_PREFIXES = frozenset(
    {
        "pcto",
        "pcdf",
        "diff",
        "cum",
        "win",
        "rank",
        "rank_dense",
        "rank_modified",
        "rank_unique",
        "pctrank",
    }
)


def _split_field_input(
    root: etree._Element, text: str, ds: etree._Element
) -> tuple[etree._Element | None, str]:
    """Split the datasource off a field reference given as input.

    The whole text is tried as a field of ``ds`` first, because a field's own name can
    look like a long form (the object-id column ``[a].[b]``). Otherwise the first name of
    a chain of two or more names is read as a datasource, by internal name or unique
    caption; when it matches none, or several by caption, ``_ref_datasource`` raises
    ToolFailure.

    Returns:
        (the datasource the text names, the field part), or (None, text) when it names none.
    """
    if _resolve_field_full(text, ds, ds.get("name", "")) is not None:
        return None, text
    split = _split_chain(text.strip())
    if split is None:
        return None, text
    return _ref_datasource(root, split[0], text), split[1]


def _other_ds_message(
    text: str, named: etree._Element, ds: etree._Element, data_source_parameter: bool
) -> str:
    """Describe a field of another datasource than the one the tool works on.

    The advice to set ``data_source_name`` is left out for Parameters: a tool can't work
    on that datasource.

    Returns:
        ``[Plan].[Amount] belongs to 'Plan', not 'Sales'.``, plus `` Set data_source_name.``
        when ``data_source_parameter`` is True.
    """
    message = f"{text} belongs to '{_ds_label(named)}', not '{_ds_label(ds)}'."
    if data_source_parameter and named.get("name") != "Parameters":
        message += " Set data_source_name."
    return message


def _resolve_any_field(
    root: etree._Element, text: str, ds: etree._Element
) -> tuple[etree._Element, dict[str, Any] | None]:
    """Look up a field in the datasource it names, else in ``ds``; any datasource is allowed.

    An unknown datasource raises ToolFailure, as in ``_split_field_input``.

    Returns:
        (the datasource searched, the info of ``_resolve_field_full`` or None).
    """
    named, part = _split_field_input(root, text, ds)
    target = ds if named is None else named
    return target, _resolve_field_full(part, target, target.get("name", ""))


_MONTH_CALL = re.compile(r"\s*month(?:-trunc)?\s*\((.*)\)\s*", re.IGNORECASE)


def _month_hint(root: etree._Element, text: str, ds: etree._Element) -> str:
    """Tell how to write the month of a date field given as ``MONTH(…)``.

    ``MONTH(…)`` is no field input, so a tool appends this to its not-found error; the
    lookup stays as it is, and a field really named so is still found. Never raises.

    Returns:
        The sentence with both spellings, in the long form for a field of another
        datasource than ``ds``, with a leading space; "" unless ``text`` is ``MONTH(…)``
        or ``MONTH-TRUNC(…)`` of a date field that is no group and not aggregated.
    """
    call = _MONTH_CALL.fullmatch(text)
    if call is None:
        return ""
    try:
        target, info = _resolve_any_field(root, call.group(1), ds)
    except ToolFailure:
        return ""
    if info is None:
        return ""
    column = info["column_elem"]
    if column.get("datatype") not in ("date", "datetime"):
        return ""
    if _is_group(column) or _is_aggregated(column):
        return ""

    def spelled(prefix: str, suffix: str) -> str:
        form = _field_info(column, target.get("name", ""), (prefix,), suffix)
        if target is ds:
            return _short_ref(str(form["qualified_name"]))
        return str(form["qualified_ref"])

    return (
        " For all years added together (January to December) use"
        f" '{spelled('mn', 'ok')}'; for a timeline, one point per month and year,"
        f" '{spelled('tmn', 'qk')}'."
    )


def _resolve_sheet_field(
    root: etree._Element,
    text: str,
    ds: etree._Element,
    *,
    data_source_parameter: bool,
    extra_prefixes: Collection[str] = (),
) -> dict[str, Any] | None:
    """Look up a field of ``ds``, the one datasource the tool works on.

    ``data_source_parameter`` tells whether the tool has a ``data_source_name``
    parameter, which the message for another datasource then suggests.
    ``extra_prefixes`` are accepted besides the prefixes with a known derivation, such
    as ``attr`` on Tooltip; the caller sets their derivation.

    Returns:
        The info of ``_resolve_field_full``; None for an unknown field, so the caller
        keeps its own not-found message.

    Raises:
        ToolFailure: If the text names an unknown or another datasource, or the field's
            prefix has no known derivation.
    """
    named, part = _split_field_input(root, text, ds)
    if named is not None and named is not ds:
        raise ToolFailure(_other_ds_message(text, named, ds, data_source_parameter))
    info = _resolve_field_full(part, ds, ds.get("name", ""))
    if info is not None:
        allowed = {*_PREFIX_TO_DERIVATION, *extra_prefixes} if extra_prefixes else None
        _check_prefix(text, info["prefix"], allowed)
    return info


def _check_prefix(
    field: str, prefix: str, allowed: Collection[str] | None = None
) -> None:
    """Check that the field's prefix is one of ``allowed``.

    By default these are the prefixes with a known derivation. Without one, the
    dependency would be a column-instance whose name says e.g. 'Hour' while its
    derivation says 'None'. A set is listed sorted in the message, so the text doesn't
    depend on the hash order.

    Raises:
        ToolFailure: If the prefix is not in ``allowed``; the message says why.
    """
    if allowed is None:
        allowed = _PREFIX_TO_DERIVATION
    if prefix not in allowed:
        names = list(allowed) if isinstance(allowed, Mapping) else sorted(allowed)
        raise ToolFailure(
            f"Field '{field}' has the unknown prefix '{prefix}'. "
            f"Use: {', '.join(names)}"
        )


def _stored_parts(
    root: etree._Element, own: etree._Element, column_ref: str
) -> tuple[etree._Element, str]:
    """Split a stored filter or sort reference into its datasource and the rest.

    A reference without a datasource part of the workbook, such as a datasource filter's
    ``[Amount]``, belongs to ``own``.

    Returns:
        (the datasource, the rest), e.g. (Plan, ``[sum:Amount:qk]``) for
        ``[federated.b].[sum:Amount:qk]``; (``own``, ``column_ref``) otherwise.
    """
    split = _split_chain(column_ref)
    if split is not None:
        wanted = _unbracket(split[0])
        for ds in root.findall("./datasources/datasource"):
            if ds.get("name") == wanted:
                return ds, split[1]
    return own, column_ref


def _name_key(name: str) -> str:
    """Bring a bracketed name into the form names are compared in.

    A one-name chain loses a leading ``:`` inside its brackets, as Tableau's
    ``[:Measure Names]``; the case is ignored.

    Returns:
        The name, bracketed and in lower case.
    """
    if _is_name_chain(name) and len(_chain_names(name)) == 1:
        name = _escape_name(_unbracket(name).lstrip(":"))
    return name.lower()


def _fallback_name(part: str) -> str:
    """Return the bracketed name of an input that is no field, compared as text.

    Returns:
        ``Foo`` and ``[Foo]`` as ``[Foo]``; a chain of several names unchanged.
    """
    text = part.strip()
    if _is_name_chain(text):
        if len(_chain_names(text)) > 1:
            return text
        text = _unbracket(text)
    return _escape_name(text)


def _stored_field_name(
    root: etree._Element, own: etree._Element, column_ref: str
) -> str:
    """Name the field of a stored filter or sort reference as a tool input takes it.

    Returns:
        The field's caption, else its internal name without brackets; a field of
        another datasource than ``own`` as ``[Plan].[Amount]``.
    """
    stored_ds, rest = _stored_parts(root, own, column_ref)
    info = _resolve_field_full(rest, stored_ds, "")
    if info is not None:
        column = info["column_elem"]
        name = column.get("caption") or _unbracket(column.get("name", ""))
    else:
        # A broken reference has no column; its own text names it
        readings = _qualifier_readings(rest)
        name = readings[0].name if readings else _unbracket(rest)
    if stored_ds is own:
        return str(name)
    return f"{_escape_name(_ds_label(stored_ds))}.{_escape_name(name)}"


def _field_matcher(
    root: etree._Element,
    own: etree._Element,
    field_name: str,
    *,
    own_only: bool = False,
) -> Callable[[str], bool]:
    """Build a test whether a stored filter or sort reference names the input field.

    ``own`` is the sheet's datasource, or the one whose filters are removed. The input
    is read once, so an unknown datasource raises before anything is removed. A
    datasource the input names must be the stored one. A plain name is looked up in the
    datasource of each stored reference and matches any derivation, however many
    prefixes; ``prefix:name:suffix`` matches only that exact form, and without a
    datasource only in ``own``. Case is ignored.

    Returns:
        A function that takes a stored column reference and tells whether it matches.

    Raises:
        ToolFailure: If the input names an unknown datasource, or, with ``own_only``,
            another datasource than ``own``.
    """
    named, part = _split_field_input(root, field_name, own)
    if own_only and named is not None and named is not own:
        raise ToolFailure(_other_ds_message(field_name, named, own, True))
    qualified = bool(_qualifier_readings(part))

    def matches(column_ref: str) -> bool:
        stored_ds, rest = _stored_parts(root, own, column_ref)
        if named is not None and stored_ds is not named:
            return False
        info = _resolve_field_full(part, stored_ds, "")
        explicit = bool(info["explicit"]) if info is not None else qualified
        if explicit and named is None and stored_ds is not own:
            return False
        if info is not None and info["explicit"]:
            # The form as typed too: a file may hold it without _field_info's correction
            forms = [str(info["qualified_name"]), str(info["typed_name"])]
            if info["number"]:
                forms = [f[:-1] + str(info["number"]) + "]" for f in forms if f]
            return rest.lower() in (f.lower() for f in forms if f)
        wanted = _name_key(
            str(info["column_elem"].get("name", ""))
            if info is not None
            else _fallback_name(part)
        )
        if _name_key(rest) == wanted:
            return True
        chained = _is_name_chain(rest) and len(_chain_names(rest)) > 1
        # [io:X:nk] is set X: it matches only an input that resolved to a set, so a
        # field X matches its own references, not those of a set with its name
        is_set = info is not None and info["column_elem"].tag == "group"
        return any(
            _name_key(r.name if chained else _escape_name(r.name)) == wanted
            for r in _qualifier_readings(rest)
            if is_set or info is None or r.prefixes[-1] != "io"
        )

    return matches


def _shelf_ref(
    root: etree._Element, field: str, ds: etree._Element
) -> tuple[str, dict[str, Any], etree._Element] | None:
    """Resolve a shelf entry in the datasource it names, else in the worksheet's.

    Any datasource of the workbook is allowed, because a sheet may blend two. The
    reference names the datasource by its internal name, also when the input gives
    its caption. A table-calc form (e.g. ``pcto:sum:Amount:qk``) keeps its instance
    name and number (``:2``) and takes derivation and type of its base prefix; outer
    prefixes must be table-calc prefixes. A Parameters field named without a
    qualifier is kept as ``[Parameters].[name]``. An unknown datasource or a prefix
    that isn't allowed raises the ToolFailure of _resolve_any_field or _check_prefix.

    Returns:
        (ref to write, info of _resolve_field_full, datasource element), or None when
        the field doesn't exist.
    """
    target, info = _resolve_any_field(root, field, ds)
    if info is None:
        return None
    _check_prefix(field, info["base_prefix"])
    for outer in info["prefixes"][:-1]:
        _check_prefix(field, outer, _TABLE_CALC_PREFIXES)
    if target.get("name") == "Parameters" and not info["explicit"]:
        return f"[Parameters].{info['column_elem'].get('name')}", info, target
    if info["number"]:
        name = f"{info['qualified_name'][:-1]}{info['number']}]"
        ref = f"{info['qualified_ref'][:-1]}{info['number']}]"
        info = {**info, "qualified_name": name, "qualified_ref": ref}
    return str(info["qualified_ref"]), info, target
