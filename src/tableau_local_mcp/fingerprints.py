"""Find and remove the device and author fingerprint Tableau writes into a workbook.

The fingerprint is up to 8 attributes on the root ``<workbook>`` and one
``WorkbookFingerprinting`` entry in its ``<document-format-change-manifest>``, each
plain or with the ``_.fcp.WorkbookFingerprinting.<true|false>...`` prefix. Every other
``_.fcp.*`` name is left alone. Only names are returned, never the ID values.

This module imports nothing from the package, so ``workbook_io`` can use it.
"""

import re

from lxml import etree

_NAMES = (
    "author-id",
    "creator-author-id",
    "machine-id",
    "creator-machine-id",
    "license-type",
    "creator-license-type",
    "site-id",
    "creator-site-id",
)
_PREFIX = r"(?:_\.fcp\.WorkbookFingerprinting\.(?:true|false)\.\.\.)?"
_ATTRIBUTE = re.compile(_PREFIX + "(?:" + "|".join(map(re.escape, _NAMES)) + ")")
_ENTRY = re.compile(_PREFIX + "WorkbookFingerprinting")
# Its own copy: this module sits below xml_order and can't import it.
_MANIFEST = "document-format-change-manifest"


def _attributes(root: etree._Element) -> list[str]:
    """Return the root's own fingerprint attribute names."""
    return [str(key) for key in root.attrib if _ATTRIBUTE.fullmatch(str(key))]


def _entries(manifest: etree._Element | None) -> list[etree._Element]:
    """Return the manifest's fingerprint entries; comments are skipped."""
    if manifest is None:
        return []
    return [
        child
        for child in manifest
        if isinstance(child.tag, str) and _ENTRY.fullmatch(child.tag)
    ]


def fingerprint_names(root: etree._Element) -> list[str]:
    """Return the stored names of the root's fingerprint attributes, then of its manifest's entries.

    Args:
        root: The ``<workbook>`` element.

    Returns:
        The names, empty when the workbook holds no fingerprint.
    """
    entries = _entries(root.find(_MANIFEST))
    return _attributes(root) + [str(entry.tag) for entry in entries]


def remove_fingerprints(root: etree._Element) -> int:
    """Remove the fingerprint attributes and manifest entries in place.

    An emptied manifest stays as an empty element. Callers serialize through
    ``workbook_bytes``, which re-indents, so the removed entries' tails need no care.

    Args:
        root: The ``<workbook>`` element.

    Returns:
        How many attributes and entries were removed, 0 when the workbook was clean.
    """
    attributes = _attributes(root)
    manifest = root.find(_MANIFEST)
    entries = _entries(manifest)
    for name in attributes:
        del root.attrib[name]
    if manifest is not None:
        for entry in entries:
            manifest.remove(entry)
    return len(attributes) + len(entries)
