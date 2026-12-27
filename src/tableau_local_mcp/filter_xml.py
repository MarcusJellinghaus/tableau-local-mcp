"""Build the XML of a categorical worksheet filter and the members it keeps or drops."""

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure

_USER_NS = "{http://www.tableausoftware.com/xml/user}"

# The values a set filter takes, ignoring case, and the member Tableau writes for them
_SET_MEMBERS = {"in": "true", "out": "false"}


def _member(value: str, column: etree._Element) -> str:
    """Write a member value as Tableau stores it in a filter.

    For a set (a ``<group>``), ``In`` and ``Out`` become ``true`` and ``false``,
    ignoring case. A string field's value is quoted, as
    ``tableau_add_datasource_filter`` writes it; a value already in quotes and other
    datatypes stay as given.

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
                "To change the members, use tableau_modify_set."
            )
        return member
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
