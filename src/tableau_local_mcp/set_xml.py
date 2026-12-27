"""Find the sets of a datasource, tell their form, read and write their members."""

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

from tableau_local_mcp.field_lookup import _measure_prefix, _resolve_field_full
from tableau_local_mcp.replies import _count
from tableau_local_mcp.value_keys import _bare_key, _value_key
from tableau_local_mcp.xml_helpers import _field_candidates

_USER = "{http://www.tableausoftware.com/xml/user}"


def _sets(ds: etree._Element) -> list[etree._Element]:
    """Return the sets of a datasource: its groups built as filter groups.

    Returns:
        The ``<group user:ui-builder='filter-group'>`` children, in file order.
    """
    return [
        g for g in ds.findall("group") if g.get(_USER + "ui-builder") == "filter-group"
    ]


def _find_set(ds: etree._Element, name: str) -> etree._Element | None:
    """Find a set by its caption or its internal name without brackets, ignoring case.

    Returns:
        The first matching set group, or None.
    """
    wanted = name.lower()
    for group in _sets(ds):
        names = (group.get("caption", ""), group.get("name", "").strip("[]"))
        if wanted in (n.lower() for n in names):
            return group
    return None


def _set_form(group: etree._Element) -> str:
    """Classify the groupfilter tree of a set.

    Returns:
        "single" for one member directly under the group, "members" for a non-empty
        union of members on one level, "mixed" for a union of members and ranges on
        one level with at least one member, "top" for an end/order Top N by records,
        else "other".
    """
    gf = group.find("groupfilter")
    if gf is None:
        return "other"
    function = gf.get("function")
    if function == "member":
        return "single"
    if function == "union":
        kids = gf.findall("*")
        if not kids or len({k.get("level") for k in kids}) != 1:
            return "other"
        functions = [k.get("function") for k in kids]
        if all(f == "member" for f in functions):
            return "members"
        if "member" in functions and all(f in ("member", "range") for f in functions):
            return "mixed"
        return "other"
    if (
        function == "end"
        and gf.find("groupfilter[@function='order']") is not None
        and gf.get("units") == "records"
    ):
        return "top"
    return "other"


def _member_elems(group: etree._Element) -> list[etree._Element]:
    """Return the member groupfilters of a "single", "members" or "mixed" set.

    Returns:
        The member groupfilters, in file order; never empty for these forms.
    """
    gf = group.find("groupfilter")
    if gf is None:
        return []
    if gf.get("function") == "member":
        return [gf]
    return gf.findall("groupfilter[@function='member']")


def _member_value(raw: str) -> str:
    r"""Return a member without outer blanks and one outer pair of '"' or '#'.

    Members compare and list by this value; an escaped ``\"`` reads as ``"``.

    Returns:
        The bare member value.
    """
    return _bare_key(raw.strip()).strip().replace('\\"', '"')


def _member_datatype(ds: etree._Element, level: str, keys: list[str]) -> str:
    """Return the datatype used to write the members of a set on ``level``.

    The field's column decides. ``level`` is an internal name, so a column with that
    name wins over one whose caption matches; a field stored only in the connection
    is found by ``_resolve_field_full``. Without a column, the first existing key
    decides: '"' is text, '#' a date, anything else a number.

    Returns:
        A Tableau datatype string.
    """
    named = [
        c for c in _field_candidates(ds) if c.get("role") and c.get("name") == level
    ]
    col: etree._Element | None = named[0] if named else None
    if col is None:
        info = _resolve_field_full(level, ds, ds.get("name", ""))
        col = info["column_elem"] if info is not None else None
    if col is not None:
        datatype: str = col.get("datatype", "string")
        return datatype
    if not keys:
        return "string"
    if keys[0].startswith('"'):
        return "string"
    if keys[0].startswith("#"):
        return "date"
    return "real"


def _write_member(
    parent: etree._Element, level: str, value: str, datatype: str
) -> etree._Element:
    """Append one member groupfilter to ``parent``, keyed by the datatype.

    Returns:
        The new groupfilter.
    """
    member = etree.SubElement(parent, "groupfilter")
    member.set("function", "member")
    member.set("level", level)
    member.set("member", _value_key(value, datatype))
    return member


def _ranking_expression(col: etree._Element) -> str:
    """Return the expression a Top N set ranks by, aggregated as on a sheet.

    Returns:
        The column name for an aggregated formula, ``SUM(<name>)`` for a number,
        ``COUNTD(<name>)`` for anything else (``_measure_prefix``).
    """
    name = col.get("name", "")
    return {"usr": name, "sum": f"SUM({name})", "ctd": f"COUNTD({name})"}[
        _measure_prefix(col)
    ]


def _names(items: list[str]) -> str:
    """Join at most 10 names, then say how many more there are.

    Returns:
        ``a, b, …`` plus `` and N more`` beyond the tenth.
    """
    text = ", ".join(items[:10])
    if len(items) > 10:
        text += f" and {len(items) - 10} more"
    return text


def _listed(names: list[str]) -> str:
    """Join names as ``a, b and c``.

    Returns:
        The joined names; one name alone, "" for none.
    """
    if len(names) <= 1:
        return "".join(names)
    return f"{', '.join(names[:-1])} and {names[-1]}"


def _values(items: list[str] | None) -> list[str]:
    """Return the member values of an input list, normalised and without duplicates.

    Returns:
        The values in input order.
    """
    return list(dict.fromkeys(_member_value(v) for v in items or []))


def _fact(label: str, items: list[str]) -> list[str]:
    """Return one reply fact naming at most 10 items, or none for no items.

    Returns:
        ``["<label> a, b"]`` or ``[]``.
    """
    return [f"{label} {_names(items)}"] if items else []


def _wrap_in_union(member: etree._Element) -> etree._Element:
    """Put a set's one member, in place, into a union that takes its user: attributes.

    Returns:
        The new union groupfilter.
    """
    union = etree.Element("groupfilter")
    # Set the attributes once the union is in the tree, so it uses the user: prefix.
    member.addprevious(union)
    union.set("function", "union")
    for key in [k for k in member.attrib if str(k).startswith(_USER)]:
        union.set(key, member.get(key, ""))
        del member.attrib[key]
    union.tail, member.tail = member.tail, None
    union.append(member)
    return union


def _change_members(
    ds: etree._Element,
    group: etree._Element,
    set_name: str,
    *,
    add_members: list[str] | None,
    remove_members: list[str] | None,
    new_members: list[str] | None,
) -> tuple[bool, list[str]]:
    """Add, remove or replace the members of a "single", "members" or "mixed" set.

    new_members replaces the members and, in a "mixed" set, drops every range. The
    tree changes only when every check passed.

    Returns:
        Whether the set changed, and the short facts of the reply: the change, or
        why there is nothing to do.

    Raises:
        ToolFailure: If a member to remove is not in the set, or the set would be
            left empty; the message says why.
    """
    members = _member_elems(group)
    level = members[0].get("level", "")
    raw = [m.get("member", "") for m in members]
    old = [_member_value(r) for r in raw]
    add, remove = _values(add_members), _values(remove_members)
    drop_ranges = False
    if new_members:
        new = _values(new_members)
        add = [v for v in new if v not in old]
        remove = [v for v in dict.fromkeys(old) if v not in new]
        drop_ranges = _set_form(group) == "mixed"

    missing = [r for r in remove if r not in old]
    if missing:
        quoted = [f"'{m}'" for m in missing]
        raise ToolFailure(
            f"{_listed(quoted)} not in set '{set_name}'. Members: {_names(old)}"
        )
    skipped = [a for a in add if a in old]
    adds = [a for a in add if a not in old]
    kept = [o for o in old if o not in remove]
    if not kept and not adds:
        raise ToolFailure(
            f"Set '{set_name}' would be empty; a set needs at least one member. "
            "To delete it, use tableau_remove_set."
        )
    if not adds and not remove and not drop_ranges:
        return False, _fact("already holds", skipped) or ["already has these members"]

    datatype = _member_datatype(ds, level, raw)
    union = members[0].getparent()
    if union is None or union is group:
        union = _wrap_in_union(members[0])
    for child in union.findall("groupfilter"):
        function = child.get("function")
        if (drop_ranges and function == "range") or (
            function == "member" and _member_value(child.get("member", "")) in remove
        ):
            union.remove(child)
    for value in adds:
        _write_member(union, level, value, datatype)

    return True, [
        *_fact("added", adds),
        *_fact("removed", remove),
        *(["removed all ranges"] if drop_ranges else []),
        *_fact("already held", skipped),
        f"now {_count(len(dict.fromkeys(kept)) + len(adds), 'member')}",
    ]
