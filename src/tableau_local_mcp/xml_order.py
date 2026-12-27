"""Tableau's workbook XML: child element order, the manifest, and new ids.

- Child element order and inserting children at their place (``_insert_in_order``,
  ``_insert_after_last``).
- The manifest helpers: ``_manifest_has``, ``_add_manifest_entry``, and
  ``_declare_marks``, which adds the entry a mark class needs (``Heatmap``).
- ``<simple-id>`` generation: ``_new_uuid``, and ``_add_simple_id``, which writes an
  id only where the manifest declares it (``_SHEET_IDS`` on worksheets and dashboards,
  ``_WINDOW_IDS`` on windows).
"""

import uuid

from lxml import etree

# Tableau DTD element order for a datasource
_DS_ELEMENT_ORDER = [
    "repository-location",
    "connection",
    "utility-dimensions",
    "dimension",
    "overridable-settings",
    "aliases",
    "column",
    "column-instance",
    "group",
    "mapped-images",
    "drill-paths",
    "unlinked-server-hierarchies",
    "folders-common",
    "folders-parameters",
    "actions",
    "calculated-members",
    "extract",
    "layout",
    "style",
    "semantic-values",
    "date-options",
    "default-date-format",
    "default-sorts",
    "field-sort-info",
    "datasource-dependencies",
    "explainability",
    "filter",
    "object-graph",
]


# Child order of <workbook>, from WorkbookFile-CT in twb_2026.3.0.xsd
_WORKBOOK_ORDER = [
    "document-format-change-manifest",
    "repository-location",
    "preferences",
    "style-theme",
    "style",
    "local-data",
    "datasources",
    "datasource-relationships",
    "mapsources",
    "shared-views",
    "actions",
    "worksheets",
    "dashboards",
    "windows",
    "datagraph",
    "thumbnails",
    "external",
    "referenced-extensions",
    "explain-data",
    "data-orientation",
    "tab-agent-config",
    "accelerator-details",
    "workbook-optimizer",
]

# Child order of <actions>, from ActionList-ActionList-CT in twb_2026.3.0.xsd
_ACTIONS_ORDER = [
    "action",
    "datasources",
    "datasource-dependencies",
    "nav-action",
    "edit-group-action",
    "edit-parameter-action",
]

# Child order of <dashboard>, from DashboardDoc-G in twb_2026.3.0.xsd
_DASHBOARD_ORDER = [
    "layout-options",
    "repository-location",
    "style",
    "size",
    "datasources",
    "datasource-dependencies",
    "zones",
    "devicelayouts",
    "simple-id",
]


# Raw zone kinds -> the word the dashboard tools take
_ZONE_KINDS: dict[str, str] = {
    "visual": "worksheet",
    "layout-basic": "container",
    "empty": "blank",
    "bitmap": "image",
    "paramctrl": "parameter",
    "color": "color-legend",
    "size": "size-legend",
    "shape": "shape-legend",
}


def _zone_kind(zone: etree._Element) -> str:
    """Tell the kind of a dashboard zone in the words the dashboard tools take.

    The kind is read from ``type-v2``, then ``type`` (older files), then an
    attribute whose name ends in ``.type-v2`` or ``.type`` (prefixed forms such as
    ``_.fcp.X.true...type-v2``). A zone without a kind but with a name is a
    worksheet; a ``layout-flow`` with ``param`` ``vert`` or ``horz`` is that
    container. Kinds not in ``_ZONE_KINDS`` are returned unchanged.

    Returns:
        The tool word, the raw kind, or ``"?"`` for a zone with neither kind nor name.
    """
    raw = zone.get("type-v2") or zone.get("type")
    if not raw:
        raw = next(
            (
                str(value)
                for key, value in zone.attrib.items()
                if str(key).endswith((".type-v2", ".type")) and value
            ),
            None,
        )
    if not raw:
        return "worksheet" if zone.get("name") else "?"
    if raw == "layout-flow" and zone.get("param") in ("vert", "horz"):
        return str(zone.get("param"))
    return _ZONE_KINDS.get(raw, raw)


def _insert_in_order(
    parent: etree._Element, tag: str, order: list[str]
) -> etree._Element:
    """Create a child ``tag`` of ``parent`` at its place in the schema's child order.

    Tableau's XML schema requires children in a strict order. The new element goes
    after the last child whose tag comes at the same or an earlier place in
    ``order``; a tag not in ``order`` is appended. The order lists are
    ``_DS_ELEMENT_ORDER`` (datasource), ``_WORKBOOK_ORDER`` (workbook) and
    ``_DASHBOARD_ORDER`` (dashboard).

    Returns:
        The newly created element (already inserted into parent).
    """
    if tag not in order:
        return etree.SubElement(parent, tag)
    tag_idx = order.index(tag)
    insert_pos = 0
    for i, child in enumerate(parent):
        if child.tag in order and order.index(child.tag) <= tag_idx:
            insert_pos = i + 1
    elem = etree.Element(tag)
    parent.insert(insert_pos, elem)
    return elem


def _insert_in_ds_order(ds: etree._Element, tag: str) -> etree._Element:
    """Create a child ``tag`` of a datasource at its place in ``_DS_ELEMENT_ORDER``.

    Returns:
        The newly created element (already inserted into ds).
    """
    return _insert_in_order(ds, tag, _DS_ELEMENT_ORDER)


_MANIFEST = "document-format-change-manifest"


def _entry_name(tag: str) -> str | None:
    """Name the feature a manifest entry declares.

    ``_.fcp.<Feature>.true...<Name>`` declares ``<Name>``, as the checker sees it after
    ``clean_fcp``; a ``false`` prefix declares nothing.

    Returns:
        The plain tag, the name after a ``true`` prefix, or None.
    """
    if not tag.startswith("_.fcp."):
        return tag
    _, sep, rest = tag.partition(".true...")
    return rest if sep else None


def _manifest_has(root: etree._Element, name: str) -> bool:
    """Tell whether the workbook's manifest declares the feature ``name``.

    Only the manifest that is a direct child of the root counts. An entry counts by its
    plain name or with a ``_.fcp.<Feature>.true...`` prefix; one with a ``false`` prefix
    doesn't. ``<ManifestByVersion />`` declares every feature.

    Returns:
        True if the manifest declares ``name`` or ``ManifestByVersion``.
    """
    manifest = root.find(_MANIFEST)
    return manifest is not None and any(
        _entry_name(child.tag) in (name, "ManifestByVersion")
        for child in manifest
        if isinstance(child.tag, str)
    )


def _add_manifest_entry(root: etree._Element, name: str) -> None:
    """Add ``<name />`` to the workbook's manifest, once, in alphabetical position.

    A workbook without a manifest gets one at its place in ``_WORKBOOK_ORDER``.
    Nothing changes when ``_manifest_has`` is already true.
    """
    if _manifest_has(root, name):
        return
    manifest = root.find(_MANIFEST)
    if manifest is None:
        manifest = _insert_in_order(root, _MANIFEST, _WORKBOOK_ORDER)
    later = [
        i
        for i, child in enumerate(manifest)
        if isinstance(child.tag, str) and child.tag > name
    ]
    manifest.insert(later[0] if later else len(manifest), etree.Element(name))


def _declare_marks(root: etree._Element, *mark_classes: str) -> None:
    """Add ``<Heatmap />`` to the manifest when one of the mark classes is Heatmap.

    ``<mark class='Heatmap'/>`` (Density) has no older form, and without the entry
    Tableau refuses the file, so the entry is added as Tableau's own save does. Call it
    with the mark classes as finally written.
    """
    if "Heatmap" in mark_classes:
        _add_manifest_entry(root, "Heatmap")


# Manifest entries that declare <simple-id>: on worksheets and dashboards, on windows
_SHEET_IDS = "SheetIdentifierTracking"
_WINDOW_IDS = "WindowsPersistSimpleIdentifiers"


def _new_uuid() -> str:
    """Return a new simple-id uuid in Tableau's form, "{XXXXXXXX-...}" in upper case.

    Returns:
        The uuid text with braces.
    """
    return "{" + str(uuid.uuid4()).upper() + "}"


def _add_simple_id(root: etree._Element, parent: etree._Element, entry: str) -> None:
    """Append ``<simple-id uuid=…>`` to ``parent`` when the manifest declares ``entry``.

    Without the entry the workbook's format has no id there, so nothing is written; the
    entry is never added. ``<simple-id>`` is the last child of a worksheet, dashboard
    and window, so call this after the parent's other children exist.
    """
    if _manifest_has(root, entry):
        etree.SubElement(parent, "simple-id").set("uuid", _new_uuid())


# Tags of all sort elements in a worksheet's <view>
_SORT_TAGS: tuple[str, ...] = (
    "computed-sort",
    "manual-sort",
    "natural-sort",
    "alphabetic-sort",
    "sort",
)

# Tags that come before a new filter or sort in a worksheet's <view>
_VIEW_PRECEDING: tuple[str, ...] = (
    "datasources",
    "mapsources",
    "datasource-dependencies",
    "filter",
    *_SORT_TAGS,
)


def _insert_after_last(
    parent: etree._Element, elem: etree._Element, preceding: tuple[str, ...]
) -> etree._Element:
    """Insert ``elem`` after the last child of ``parent`` whose tag is in ``preceding``.

    With no such child, ``elem`` becomes the first child.

    Returns:
        The inserted element.
    """
    pos = 0
    for i, child in enumerate(parent):
        if child.tag in preceding:
            pos = i + 1
    parent.insert(pos, elem)
    return elem
