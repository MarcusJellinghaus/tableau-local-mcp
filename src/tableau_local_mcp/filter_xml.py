"""Build the XML of worksheet filters and the members a categorical one keeps or drops.

Also the Measure Names XML of a table: the filter's members and the order of the
measures.
"""

from collections.abc import Callable

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

_USER_NS = "{http://www.tableausoftware.com/xml/user}"

# The values a set filter takes, ignoring case, and the member Tableau writes for them
_SET_MEMBERS = {"in": "true", "out": "false"}


def _member(value: str, column: etree._Element) -> str:
    """Write a member value as Tableau stores it in a filter.

    For a set (a ``<group>``), ``In`` and ``Out`` become ``true`` and ``false``,
    ignoring case. A string field's value is quoted, as
    ``add_data_source_filter`` writes it; a value already in quotes and other
    datatypes stay as given. A bin's values are its bin numbers, never quoted.

    Returns:
        The value to write into the ``member`` attribute.

    Raises:
        ToolFailure: If a set filter gets a value other than In or Out.
    """
    if column.tag == "group":
        member = _SET_MEMBERS.get(value.strip().lower())
        if member is None:
            raise ToolFailure(
                "A set filter takes 'In' or 'Out'. "
                "To change the members, use modify_set."
            )
        return member
    if column.find("calculation[@class='bin']") is not None:
        return value
    if column.get("datatype", "string") == "string" and not value.startswith('"'):
        return f'"{value}"'
    return value


def _categorical_filter(
    values: list[str] | None,
    mode: str,
    qualified_ref: str,
    qualified_name: str,
    column: etree._Element,
) -> etree._Element:
    """Build a detached categorical ``<filter>`` for mode include, exclude or all.

    Returns:
        The filter element.

    Raises:
        ToolFailure: If include or exclude come without values, or ``_member``
            refuses a value; the message says why.
    """
    nsmap = {"user": "http://www.tableausoftware.com/xml/user"}
    filt = etree.Element("filter", nsmap=nsmap)
    filt.set("class", "categorical")
    filt.set("column", qualified_ref)

    if mode == "all":
        # All values; the tool shows the filter box for this mode
        gf = etree.SubElement(filt, "groupfilter")
        gf.set("function", "level-members")
        gf.set("level", qualified_name)
        gf.set(f"{_USER_NS}ui-enumeration", "all")
        gf.set(f"{_USER_NS}ui-marker", "enumerate")
        return filt

    if not values:
        raise ToolFailure(f"'values' required for categorical {mode} filter.")

    if mode == "include":
        gf = etree.SubElement(filt, "groupfilter")
        if len(values) == 1:
            # Single value — use member function
            gf.set("function", "member")
            gf.set("level", qualified_name)
            gf.set("member", _member(values[0], column))
            gf.set(f"{_USER_NS}ui-domain", "relevant")
        else:
            # Multiple values — use union
            gf.set("function", "union")
            gf.set(f"{_USER_NS}ui-domain", "database")
        gf.set(f"{_USER_NS}ui-enumeration", "inclusive")
        gf.set(f"{_USER_NS}ui-marker", "enumerate")
        if len(values) > 1:
            for val in values:
                member = etree.SubElement(gf, "groupfilter")
                member.set("function", "member")
                member.set("level", qualified_name)
                member.set("member", _member(val, column))
    else:
        gf = etree.SubElement(filt, "groupfilter")
        gf.set("function", "except")
        gf.set(f"{_USER_NS}ui-domain", "database")
        gf.set(f"{_USER_NS}ui-enumeration", "inclusive")
        gf.set(f"{_USER_NS}ui-marker", "enumerate")

        # All members
        all_members = etree.SubElement(gf, "groupfilter")
        all_members.set("function", "level-members")
        all_members.set("level", qualified_name)

        # Members to exclude
        if len(values) == 1:
            exc = etree.SubElement(gf, "groupfilter")
            exc.set("function", "member")
            exc.set("level", qualified_name)
            exc.set("member", _member(values[0], column))
        else:
            exc_union = etree.SubElement(gf, "groupfilter")
            exc_union.set("function", "union")
            for val in values:
                member = etree.SubElement(exc_union, "groupfilter")
                member.set("function", "member")
                member.set("level", qualified_name)
                member.set("member", _member(val, column))

    return filt


def _quantitative_filter(
    min_value: str | None, max_value: str | None, mode: str, qualified_ref: str
) -> etree._Element:
    """Build a detached quantitative ``<filter>`` for mode range, min or max.

    Returns:
        The filter element.

    Raises:
        ToolFailure: If a bound the mode needs is missing; the message says why.
    """
    nsmap = {"user": "http://www.tableausoftware.com/xml/user"}
    filt = etree.Element("filter", nsmap=nsmap)
    filt.set("class", "quantitative")
    filt.set("column", qualified_ref)
    filt.set("included-values", "in-range")

    if mode == "range":
        if not min_value or not max_value:
            raise ToolFailure(
                "Both 'min_value' and 'max_value' required for quantitative range filter."
            )
        etree.SubElement(filt, "min").text = min_value
        etree.SubElement(filt, "max").text = max_value
        return filt

    if mode == "min":
        if not min_value:
            raise ToolFailure("'min_value' required for quantitative min filter.")
        etree.SubElement(filt, "min").text = min_value
        return filt

    if not max_value:
        raise ToolFailure("'max_value' required for quantitative max filter.")
    etree.SubElement(filt, "max").text = max_value
    return filt


def _measure_groupfilter(level: str, refs: list[str]) -> etree._Element:
    """Build the detached groupfilter of a Measure Names filter.

    A ``union`` with ``user:op='manual'``, one ``member`` child per ref, quoted, in the
    order of ``refs``. lxml escapes the quotes on write; a pre-escaped ``&quot;`` would
    be doubled.

    Returns:
        The ``<groupfilter function='union'>`` element.
    """
    gf = etree.Element("groupfilter")
    gf.set("function", "union")
    gf.set(f"{_USER_NS}op", "manual")
    for ref in refs:
        member = etree.SubElement(gf, "groupfilter")
        member.set("function", "member")
        member.set("level", level)
        member.set("member", f'"{ref}"')
    return gf


def _manual_sort(
    column: str, values: list[str], direction: str = "ASC"
) -> etree._Element:
    """Build a detached ``<manual-sort>`` on column, one quoted bucket per value.

    Returns:
        The ``<manual-sort>`` element; its ``<dictionary>`` holds the buckets in the
        order of ``values``.
    """
    sort_elem = etree.Element("manual-sort")
    sort_elem.set("column", column)
    sort_elem.set("direction", direction)
    dictionary = etree.SubElement(sort_elem, "dictionary")
    for val in values:
        bucket = etree.SubElement(dictionary, "bucket")
        bucket.text = f'"{val}"'
    return sort_elem


def _measure_sort(column: str, refs: list[str]) -> etree._Element:
    """Build the detached ``<manual-sort>`` that shows the measures in the order of refs.

    The members of a Measure Names filter don't set the order; without this sort
    Tableau shows the measures alphabetically.

    Returns:
        The ``<manual-sort>`` on the Measure Names column ``column``.
    """
    return _manual_sort(column, refs)


def _shown_measure_order(
    view: etree._Element, column: str, members: list[str], key: Callable[[str], str]
) -> list[str]:
    """Order the members of a Measure Names filter as the table shows its columns.

    The members don't set the order: the ``<manual-sort>`` on ``column`` does, its
    buckets first and in their order. Tableau shows the other measures alphabetically,
    here by ``key`` ignoring case.

    Returns:
        The members, each once, in the order of the table's columns.
    """
    buckets: list[str] = []
    for sort_elem in view.findall("manual-sort"):
        if sort_elem.get("column") == column:
            buckets = [str(b.text or "").strip('"') for b in sort_elem.iter("bucket")]
    unique = list(dict.fromkeys(members))
    named = [b for b in dict.fromkeys(buckets) if b in unique]
    rest = sorted((m for m in unique if m not in named), key=lambda m: key(m).lower())
    return named + rest


def _measure_names_filter(view: etree._Element | None) -> etree._Element | None:
    """Find the view's Measure Names filter.

    Returns:
        The ``<filter>`` whose column ends with ``].[:Measure Names]``, or None
        without one or without a view.
    """
    if view is None:
        return None
    return next(
        (
            f
            for f in view.findall("filter")
            if f.get("column", "").endswith("].[:Measure Names]")
        ),
        None,
    )


def _shown_measures(
    view: etree._Element, filt: etree._Element, key: Callable[[str], str]
) -> list[str] | None:
    """List the measures the sheet shows, in order, as full refs without quotes.

    The order is that of ``_shown_measure_order``: the ``<manual-sort>`` first, the
    rest alphabetically by ``key``.

    Returns:
        The refs, e.g. ``[ds].[sum:Amount:qk]``, each once; None when the filter's top
        groupfilter isn't ``union`` or ``member`` ("all", "all except"), since its
        members then don't tell what the sheet shows.
    """
    top = filt.find("groupfilter")
    if top is None or top.get("function") not in ("union", "member"):
        return None
    members = [
        str(g.get("member", "")).strip('"')
        for g in filt.iter("groupfilter")
        if g.get("function") == "member"
    ]
    return _shown_measure_order(view, filt.get("column", ""), members, key)


def _sheet_measures(
    table: etree._Element, key: Callable[[str], str]
) -> list[str] | None:
    """List the measures a sheet's Measure Names filter shows, in order.

    Returns:
        The refs of ``_shown_measures``; None without a view, without a Measure Names
        filter, or for a filter that doesn't list the measures.
    """
    view = table.find("view")
    filt = _measure_names_filter(view)
    if view is None or filt is None:
        return None
    return _shown_measures(view, filt, key)
