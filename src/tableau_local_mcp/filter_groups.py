"""The other worksheets that share a filter through its ``filter-group`` number.

Imports nothing from the package.
"""

from lxml import etree

_MAX_SHEETS = 10  # sheets the note names before "N more"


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
        and any(
            f.get("filter-group") in groups for f in ws.findall("./table/view/filter")
        )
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
