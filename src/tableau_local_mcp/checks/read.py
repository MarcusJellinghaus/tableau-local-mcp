"""Read a workbook file once: the archive, its one .twb, and the parsed XML."""

import re
import zipfile
from copy import deepcopy
from pathlib import Path

from lxml import etree

from .findings import Finding
from .package import DAMAGE_ERRORS, archive_findings

SCHEMAS_DIR = Path(__file__).parents[1] / "schemas"

_Read = tuple[etree._Element | None, list[str] | None, list[Finding]]

# A feature-flag prefix Tableau writes before element and attribute names
_FCP = re.compile(r"_\.fcp\.[A-Za-z0-9_]+\.(true|false)\.\.\.")


def _drop(element: etree._Element) -> None:
    """Remove an element from its parent; the text after it stays where it was."""
    parent = element.getparent()
    if parent is None:
        return
    if element.tail:
        previous = element.getprevious()
        if previous is not None:
            previous.tail = (previous.tail or "") + element.tail
        else:
            parent.text = (parent.text or "") + element.tail
    parent.remove(element)


def clean_fcp(root: etree._Element) -> etree._Element:
    """Return a copy without `false` feature-flag names and with `true` ones unprefixed.

    Tableau reads a workbook this way, so the checks see what Tableau sees. Only element
    and attribute names are cleaned, not attribute values or text; the root is not
    changed.

    Returns:
        The cleaned copy.
    """
    copy = deepcopy(root)
    # Elements only: comments and processing instructions have no name to clean.
    for element in list(copy.iter(etree.Element)):
        match = _FCP.match(element.tag)
        if match and match.group(1) == "false":
            _drop(element)
            continue
        if match:
            element.tag = element.tag[match.end() :]
        for name in list(element.attrib):
            match = _FCP.match(str(name))
            if not match:
                continue
            value = element.attrib.pop(name)
            if match.group(1) == "true":
                element.set(str(name)[match.end() :], value)
    return copy


def _first_twb(archive: zipfile.ZipFile) -> tuple[str | None, list[Finding]]:
    """Pick the .twb entry that is read: the first one, as the server reads it.

    Returns:
        Its name (None when there is none) and a package finding unless the archive
        holds exactly one .twb.
    """
    names = [n for n in archive.namelist() if n.lower().endswith(".twb")]
    first = names[0] if names else None
    if len(names) == 1:
        return first, []
    message = f"the package must hold one .twb, found {names}"
    return first, [Finding("problem", "package", "package", message)]


def read_twb(path: Path) -> bytes:
    """Return the workbook XML of a .twb, or of the first .twb in a .twbx.

    Raises:
        ValueError: If a .twbx holds no .twb.
    """
    if path.suffix.lower() != ".twbx":
        return path.read_bytes()
    with zipfile.ZipFile(path) as archive:
        name, _ = _first_twb(archive)
        if name is None:
            raise ValueError("the archive holds no .twb")
        return archive.read(name)


def package_entries(path: Path) -> list[str] | None:
    """Return the entry names of a .twbx without checking it; an OSError propagates.

    Returns:
        The names; None for a .twb or a damaged archive.
    """
    if path.suffix.lower() != ".twbx":
        return None
    try:
        with zipfile.ZipFile(path) as archive:
            return archive.namelist()
    except DAMAGE_ERRORS:
        return None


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


def _parser(huge: bool) -> etree.XMLParser:
    """Return the server's workbook parser, with libxml2's size limits lifted if huge.

    The options are the server's own (twb_writer.xml_parser), written out because this
    package imports nothing else from tableau_local_mcp.

    Returns:
        A new parser.
    """
    return etree.XMLParser(
        remove_blank_text=False,
        strip_cdata=False,
        resolve_entities=False,
        no_network=True,
        huge_tree=huge,
    )


def _parse(data: bytes, found: list[Finding]) -> etree._Element:
    """Parse as the server does; a file only huge_tree reads gets a warning in found.

    Returns:
        The root.

    Raises:
        XMLSyntaxError: The first parser's error, when neither parser reads the file.
    """
    try:
        return etree.fromstring(data, _parser(False))
    except etree.XMLSyntaxError as first:
        try:
            root = etree.fromstring(data, _parser(True))
        except etree.XMLSyntaxError:
            raise first from None
        message = f"the server can't read this file: {first.msg}"
        found.append(Finding("warning", "server-refuses", "workbook", message))
        return root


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
                name, twb_found = _first_twb(archive)
                found += twb_found
                if name is None:
                    return None, entries, found
                data = archive.read(name)
        else:
            data = path.read_bytes()
        return _parse(data, found), entries, found
    except DAMAGE_ERRORS as error:
        return None, entries, [*found, _unreadable(error)]
