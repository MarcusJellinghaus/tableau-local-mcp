"""Read a workbook file once: the archive, its one .twb, and the parsed XML."""

import zipfile
from pathlib import Path

from lxml import etree

from .findings import Finding
from .package import DAMAGE_ERRORS, archive_findings

SCHEMAS_DIR = Path(__file__).parents[1] / "schemas"

_Read = tuple[etree._Element | None, list[str] | None, list[Finding]]


def read_twb(path: Path) -> bytes:
    """Return the workbook XML of a .twb or .twbx.

    Raises:
        ValueError: If a .twbx doesn't hold exactly one .twb.
    """
    if path.suffix.lower() != ".twbx":
        return path.read_bytes()
    with zipfile.ZipFile(path) as archive:
        names = [n for n in archive.namelist() if n.lower().endswith(".twb")]
        if len(names) != 1:
            raise ValueError(f"the archive must hold one .twb, found {names}")
        return archive.read(names[0])


def _unreadable(error: Exception) -> Finding:
    """Name what is damaged without the path or the type of the error.

    Returns:
        The unreadable finding.
    """
    if isinstance(error, etree.XMLSyntaxError):
        reason = str(error.msg)
    else:
        reason = str(error) or "the file is damaged"
    return Finding(
        "problem", "unreadable", "workbook", f"can't read the file: {reason}"
    )


def _parse(data: bytes) -> etree._Element:
    # huge_tree: thumbnails can exceed the parser's default text limit.
    parser = etree.XMLParser(huge_tree=True, resolve_entities=False)
    return etree.fromstring(data, parser)


def read_package(path: Path) -> _Read:
    """Read a .twb or .twbx once; an OSError from opening the file propagates.

    With two or more .twb, the first one (as the server reads it) is parsed, so its tree
    is checked too.

    Returns:
        The root (None when the file is damaged or a .twbx holds no .twb), the zip entry
        names (None for a .twb) and the findings about the file itself.
    """
    found: list[Finding] = []
    entries: list[str] | None = None
    try:
        if path.suffix.lower() == ".twbx":
            with zipfile.ZipFile(path) as archive:
                entries = archive.namelist()
                found += archive_findings(archive)
                names = [n for n in entries if n.lower().endswith(".twb")]
                if len(names) != 1:
                    message = f"the package must hold one .twb, found {names}"
                    found.append(Finding("problem", "package", "package", message))
                if not names:
                    return None, entries, found
                data = archive.read(names[0])
        else:
            data = path.read_bytes()
        return _parse(data), entries, found
    except DAMAGE_ERRORS as error:
        return None, entries, [*found, _unreadable(error)]
