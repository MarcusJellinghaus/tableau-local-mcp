"""The ``filter-group`` numbers of shared filters and the worksheets that share one.

Imports nothing from the package.
"""

from lxml import etree

_MAX_SHEETS = 10  # sheets the note names before "N more"
# Tableau doesn't share the filters of group 1: a card changes its own sheet only.
# Its own workbooks start at 3.
_FIRST_GROUP = 3


def _view_filters(ws: etree._Element) -> list[etree._Element]:
    """Return the filters of a worksheet's view.

    Returns:
        The ``<filter>`` children of ``table/view``, in document order.
    """
    return ws.findall("./table/view/filter")


def _shared_sheets(
    root: etree._Element, ws: etree._Element, filt: etree._Element
) -> list[str]:
    """Name the other worksheets that share a filter through its filter-group number.

    Args:
        root: The workbook root.
        ws: The worksheet the filter belongs to; never named.
        filt: The ``<filter>`` element.

    Returns:
        The names of the other top-level worksheets with a view filter of the same
        ``filter-group``, in document order; empty when the filter has none.
    """
    group = filt.get("filter-group")
    if not group:
        return []
    # That equal filter-group numbers mean one shared filter is Tableau
    # knowledge, not proven by this repo. Story points hold nested worksheets
    # with their own filters, so only the top-level ./worksheets/worksheet count.
    return [
        other.get("name", "")
        for other in root.findall("./worksheets/worksheet")
        if other is not ws
        and any(f.get("filter-group") == group for f in _view_filters(other))
    ]


def _next_filter_group(root: etree._Element) -> int:
    """Return the number for a new shared filter.

    Every ``<filter>`` of the workbook counts, also those of shared views and stories,
    so the new filter joins no existing one.

    Returns:
        1 + the highest ``filter-group`` number, at least ``_FIRST_GROUP``.
    """
    numbers = (f.get("filter-group", "") for f in root.iter("filter"))
    highest = max((int(n) for n in numbers if n.isdigit()), default=0)
    return max(highest + 1, _FIRST_GROUP)


def _sharing_note(
    root: etree._Element,
    sheet_name: str,
    removed: list[etree._Element],
    replaced: bool,
) -> str:
    """Name the other worksheets that keep a removed filter's filter group.

    Args:
        root: The workbook root.
        sheet_name: The worksheet the filters were removed from; never named.
        removed: The removed ``<filter>`` elements.
        replaced: True when a new filter replaced them, False when they were
            only removed.

    Returns:
        ``No longer shared; the old filter stays on 'A', 'B'.`` when replaced,
        ``The shared filter stays on 'A', 'B'.`` when removed, or ``""`` when
        no other worksheet has one of the removed filters' numbers.
    """
    groups = {group for f in removed if (group := f.get("filter-group"))}
    if not groups:
        return ""
    # That equal filter-group numbers mean one shared filter is Tableau
    # knowledge, not proven by this repo. Only the attribute on <filter> is
    # read: the filter-group value of user:ui-builder on sets is unrelated.
    # Story points hold nested worksheets with their own filters, so only the
    # top-level ./worksheets/worksheet counts.
    sheets = [
        ws.get("name", "")
        for ws in root.findall("./worksheets/worksheet")
        if ws.get("name") != sheet_name
        and any(f.get("filter-group") in groups for f in _view_filters(ws))
    ]
    if not sheets:
        return ""
    names = [f"'{sheet}'" for sheet in sheets[:_MAX_SHEETS]]
    if len(sheets) > _MAX_SHEETS:
        names.append(f"{len(sheets) - _MAX_SHEETS} more")
    listed = ", ".join(names)
    if replaced:
        return f"No longer shared; the old filter stays on {listed}."
    return f"The shared filter stays on {listed}."
