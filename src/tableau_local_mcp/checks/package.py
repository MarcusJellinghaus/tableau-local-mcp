"""Checks of a .twbx archive, and its comparison with the file it was made from."""

import zipfile
import zlib
from collections import Counter
from pathlib import Path, PurePosixPath, PureWindowsPath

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


def _tidy(path: str) -> str:
    """Write a path with / separators and without a leading ./, as it is reported.

    Returns:
        The tidied path; its case is kept.
    """
    path = path.replace("\\", "/")
    while path.startswith("./"):
        path = path[2:]
    return path


def _is_relative(path: str) -> bool:
    """Tell whether a path points into the package: not absolute and not a URL.

    Returns:
        False for a Windows or POSIX absolute path and for a URL, else True.
    """
    if "://" in path:
        return False
    return not (
        PureWindowsPath(path).is_absolute() or PurePosixPath(path).is_absolute()
    )


def _relative_paths(paths: list[str]) -> list[str]:
    """Return the paths that point into the package, tidied, each once, in order."""
    return list(dict.fromkeys(_tidy(p) for p in paths if _is_relative(p)))


def _live_paths(datasource: etree._Element) -> list[str]:
    """Return the files of the datasource's own connections, joined to their directory."""
    paths = []
    for top in datasource.findall("connection"):
        for connection in top.iter("connection"):
            filename = connection.get("filename")
            if not filename:
                continue
            directory = connection.get("directory")
            if not _is_relative(filename) or directory is None:
                paths.append(filename)
            else:
                paths.append(f"{directory}/{filename}")
    return paths


def data_file_findings(root: etree._Element, entries: list[str]) -> list[Finding]:
    """Find the relative data files and images the workbook refers to but doesn't pack.

    An enabled extract replaces the live files of its datasource, so a datasource with
    one is checked for the extract only. Absolute paths point outside the package on
    purpose and URLs are fetched, so neither is checked. Tableau Public refuses a
    datasource without an extract, so one that reads a packed live file is reported.

    Returns:
        A problem per missing extract, a warning per missing live file or image, and a
        warning per packed live file of a datasource without an enabled extract.
    """
    packed = {_tidy(entry).casefold() for entry in entries}
    found = []

    def missing(paths: list[str]) -> list[str]:
        return [p for p in _relative_paths(paths) if p.casefold() not in packed]

    for datasource in root.findall("datasources/datasource"):
        owner = (
            f"datasource {datasource.get('caption') or datasource.get('name', '')!r}"
        )
        extracts = datasource.findall("extract[@enabled='true']")
        if extracts:
            dbnames = [
                c.get("dbname", "") for e in extracts for c in e.iter("connection")
            ]
            found += [
                Finding(
                    "problem", "data-file", owner, f"extract {p} is not in the package"
                )
                for p in missing([d for d in dbnames if d])
            ]
        else:
            paths = _live_paths(datasource)
            found += [
                Finding(
                    "warning", "data-file", owner, f"file {p} is not in the package"
                )
                for p in missing(paths)
            ]
            found += [
                Finding(
                    "warning",
                    "data-file",
                    owner,
                    f"reads the packed file {p} without an extract; Tableau Public "
                    "refuses such a workbook. Create it again with "
                    "tableau_create_workbook.",
                )
                for p in _relative_paths(paths)
                if p.casefold() in packed
            ]
    for dashboard in root.findall("dashboards/dashboard"):
        owner = f"dashboard {dashboard.get('name')!r}"
        images = [
            z.get("param", "")
            for z in dashboard.iter("zone")
            if z.get("type-v2") == "bitmap"
        ]
        found += [
            Finding("warning", "data-file", owner, f"image {p} is not in the package")
            for p in missing([i for i in images if i])
        ]
    return found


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
