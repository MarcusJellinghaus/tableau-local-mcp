"""Checks of a .twbx archive, and its comparison with the file it was made from."""

import zipfile
import zlib
from collections import Counter
from pathlib import Path

from lxml import etree

from .findings import Finding

# What a damaged file raises while it is unzipped and parsed. OSError is not among them:
# a file that can't be opened is the caller's error, not damage.
DAMAGE_ERRORS = (
    EOFError,
    ValueError,
    RuntimeError,
    NotImplementedError,
    zipfile.BadZipFile,
    zlib.error,
    etree.XMLSyntaxError,
)


def _package(message: str) -> Finding:
    return Finding("problem", "package", "package", message)


def archive_findings(archive: zipfile.ZipFile) -> list[Finding]:
    """Find a broken entry, or else entries stored twice under one name.

    Returns:
        One package finding per broken entry (the first only) or per repeated name.
    """
    broken = archive.testzip()
    if broken:
        return [_package(f"broken entry {broken}")]
    counts = Counter(archive.namelist())
    return [
        _package(f"duplicate package entry: {n}") for n, k in counts.items() if k > 1
    ]


def _crcs(path: Path) -> dict[str, int]:
    with zipfile.ZipFile(path) as archive:
        return {info.filename: info.CRC for info in archive.infolist()}


def package_changes(path: Path, original: Path) -> list[str]:
    """List the entries besides the .twb that differ from the original's, one text each.

    A save may change the .twb only. Both files must be .twbx, else there is nothing to
    compare; an archive that can't be read gives no text, since the check of the file
    itself reports it.

    Returns:
        "package: entry <name> added, removed or changed" per entry, sorted by name.
    """
    if path.suffix.lower() != ".twbx" or original.suffix.lower() != ".twbx":
        return []
    try:
        after, before = _crcs(path), _crcs(original)
    except DAMAGE_ERRORS:
        return []
    return [
        f"package: entry {name} added, removed or changed"
        for name in sorted(before.keys() | after.keys())
        if not name.lower().endswith(".twb") and before.get(name) != after.get(name)
    ]
