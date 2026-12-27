"""Preview images of sheets, which renaming and removing a worksheet or dashboard update.

A workbook saved by Tableau holds one preview per sheet in
``<thumbnails><thumbnail name=…>``. Names are compared in Python with the
workbook's own spelling, never in XPath.
"""

from collections.abc import Iterable

from lxml import etree


def _remove_thumbnails(root: etree._Element, names: Iterable[str]) -> set[str]:
    """Delete every preview whose name is exactly one of ``names``.

    ``<thumbnails>`` goes when this call emptied it.

    Returns:
        The names of the deleted previews; empty without ``<thumbnails>``.
    """
    thumbnails = root.find("thumbnails")
    if thumbnails is None:
        return set()
    wanted = set(names)
    removed: set[str] = set()
    for thumb in thumbnails.findall("thumbnail"):
        name = thumb.get("name")
        if name is not None and name in wanted:
            thumbnails.remove(thumb)
            removed.add(name)
    if removed and len(thumbnails) == 0:
        root.remove(thumbnails)
    return removed


def _rename_thumbnails(root: etree._Element, old: str, new: str) -> bool:
    """Rename the previews of sheet ``old`` to ``new``.

    Call it with ``old != new`` before the sheet element is renamed. Previews
    already named ``new`` belong to no sheet and are deleted first. The previews
    named ``old`` stay when a worksheet and a dashboard (direct children of
    ``<worksheets>`` and ``<dashboards>``) both have that name: the preview's
    owner is then unknown. ``<thumbnails>`` goes when this call emptied it.

    Returns:
        Whether a preview was renamed.
    """
    thumbnails = root.find("thumbnails")
    if thumbnails is None:
        return False
    deleted = False
    for thumb in thumbnails.findall("thumbnail"):
        if thumb.get("name") == new:
            thumbnails.remove(thumb)
            deleted = True
    shared = any(
        ws.get("name") == old for ws in root.findall("./worksheets/worksheet")
    ) and any(db.get("name") == old for db in root.findall("./dashboards/dashboard"))
    renamed = False
    if not shared:
        for thumb in thumbnails.findall("thumbnail"):
            if thumb.get("name") == old:
                thumb.set("name", new)
                renamed = True
    if deleted and len(thumbnails) == 0:
        root.remove(thumbnails)
    return renamed
