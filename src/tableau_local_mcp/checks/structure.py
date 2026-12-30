"""Checks of a workbook's structure: schema, names and windows, zones, manifest."""

import re
from collections import Counter
from collections.abc import Iterable
from copy import deepcopy
from functools import cache
from typing import Any

from lxml import etree

from .findings import Finding, Severity
from .read import SCHEMAS_DIR
from .references import Fields, column_instances, names, use_problem

NEWEST_SCHEMA = "twb_2026.3.0.xsd"
# Releases with a packaged schema; schema findings of other releases are warnings.
_PACKAGED_RELEASES = frozenset({"2026.1", "2026.2", "2026.3"})
# (list tag, item tag) under the root -> the owner kind of a schema finding inside it
_OWNERS = {
    ("worksheets", "worksheet"): "worksheet",
    ("dashboards", "dashboard"): "dashboard",
    ("datasources", "datasource"): "datasource",
}
_POSITION = re.compile(r"\[\d+\]")

# Sort tags of the new format; Tableau opens them only when the manifest declares them
_NEW_SORT_TAGS = ("computed-sort", "manual-sort", "natural-sort", "alphabetic-sort")
_SORT_ENTRY = "SortTagCleanup"
# period-type-v2 on a filter needs it; without it Tableau opens the older period-type
_DATE_ENTRY = "ISO8601PeriodTypes"
_ALL_ENTRIES = "ManifestByVersion"
# <mark class='Heatmap'> (Density) needs it; there is no older form
_HEATMAP_ENTRY = "Heatmap"
# Manifest entry -> where the <simple-id> it declares sits; without it there is no id
_SHEET_ID_ENTRY = "SheetIdentifierTracking"
_ID_ENTRIES = {
    _SHEET_ID_ENTRY: (
        "worksheets/worksheet/simple-id",
        "dashboards/dashboard/simple-id",
    ),
    "WindowsPersistSimpleIdentifiers": ("windows/window/simple-id",),
}

# Zones that belong to a sheet; None is the sheet itself. Others may have any name.
_SHEET_ZONES = {
    None,
    "visual",
    "color",
    "shape",
    "size",
    "map",
    "highlighter",
    "filter",
    "currpage",
}
# Zones of a sheet that Tableau shows only while the sheet has a zone on the same board
_SHEET_CONTROLS = frozenset({"filter", "color", "size", "shape"})
# Zone positions are 1/100000 of the dashboard; Tableau may round up a little.
_ZONE_MAX = 100_000
_ZONE_ROUNDING = 100


@cache
def _schema() -> etree.XMLSchema:
    """Return the newest schema, its imports without a location pointed to our stand-ins."""
    xsd = etree.parse(str(SCHEMAS_DIR / "tableau" / NEWEST_SCHEMA))
    stand_ins = {
        "http://www.tableausoftware.com/xml/user": "user.xsd",
        "http://www.w3.org/XML/1998/namespace": "xml.xsd",
    }
    for element in xsd.getroot().findall("{http://www.w3.org/2001/XMLSchema}import"):
        stand_in = SCHEMAS_DIR / stand_ins[element.get("namespace", "")]
        element.set("schemaLocation", stand_in.as_uri())
    return etree.XMLSchema(xsd)


def _schema_severity(root: etree._Element) -> Severity:
    """Return "warning" when source-build names a release no packaged schema describes.

    Such a file may follow an older or newer schema than the one it is checked against.
    A missing or unreadable source-build keeps schema findings problems.
    """
    match = re.match(r"(\d+)\.(\d+)", root.get("source-build") or "")
    if match is None:
        return "problem"
    release = f"{int(match[1])}.{int(match[2])}"
    return "problem" if release in _PACKAGED_RELEASES else "warning"


def _owner(element: etree._Element) -> str:
    """Return the top-level worksheet, dashboard or datasource holding element, or workbook."""
    chain = [element, *element.iterancestors()]  # from element up to the root
    if len(chain) >= 3:
        item, collection = chain[-3], chain[-2]
        kind = _OWNERS.get((str(collection.tag), str(item.tag)))
        if kind is not None:
            return f"{kind} {item.get('name')!r}"
    return "workbook"


def _declared(root: etree._Element, entry: str) -> bool:
    """Tell whether the (cleaned) root's manifest declares entry.

    Returns:
        True if the manifest has <entry /> or <ManifestByVersion />.
    """
    manifest = root.find("document-format-change-manifest")
    entries = {child.tag for child in manifest} if manifest is not None else set()
    return bool(entries & {entry, _ALL_ENTRIES})


def _schema_copy(root: etree._Element) -> etree._Element:
    """Return a copy for the schema: the older forms the manifest asks for, renamed.

    The newest schema knows only the new forms. Where the manifest doesn't declare a new
    form, Tableau opens the older one, so the copy gives it the schema's name. Without
    SheetIdentifierTracking, worksheets and dashboards have no <simple-id>, which the
    schema requires: the copy gives each one a placeholder. The placeholders are
    numbered, since the schema requires unique ids, and fixed, so a file and its tree
    in memory give the same findings. Windows get none; the schema doesn't require it.
    """
    copy = deepcopy(root)
    if not _declared(copy, _DATE_ENTRY):
        for filt in copy.iter("filter"):
            if "period-type" in filt.attrib and "period-type-v2" not in filt.attrib:
                filt.set("period-type-v2", filt.attrib.pop("period-type"))
    if not _declared(copy, _SHEET_ID_ENTRY):
        sheets = copy.findall("worksheets/worksheet") + copy.findall(
            "dashboards/dashboard"
        )
        without_id = (s for s in sheets if s.find("simple-id") is None)
        for n, sheet in enumerate(without_id):
            uuid = f"{{00000000-0000-4000-8000-{n:012d}}}"
            etree.SubElement(sheet, "simple-id", uuid=uuid)
    return copy


def schema_findings(root: etree._Element) -> list[Finding]:
    """Return the errors of the newest schema; it also accepts workbooks with version 18.1.

    The schema sees a copy with the older forms the manifest asks for renamed to the
    schema's (see _schema_copy). A finding names its element by path without positions
    and holds no line number, so a file and the same tree changed in memory give the
    same finding.
    """
    root = _schema_copy(root)
    schema = _schema()
    schema.validate(root)
    severity = _schema_severity(root)
    error_log: Any = schema.error_log  # lxml-stubs doesn't know it is iterable
    found = []
    for error in error_log:
        path = error.path or ""
        try:
            hits = root.xpath(path) if path else []
        except etree.XPathError:
            hits = []  # e.g. a prefix the path uses but xpath() doesn't know
        element = hits[0] if isinstance(hits, list) and hits else None
        owner = _owner(element) if isinstance(element, etree._Element) else "workbook"
        message = f"{_POSITION.sub('', path)}: {error.message}"
        found.append(Finding(severity, "schema", owner, message))
    return found


def _duplicates(kind: str, values: Iterable[str | None]) -> list[str]:
    counts = Counter(value for value in values if value)
    return [f"duplicate {kind}: {value}" for value, n in counts.items() if n > 1]


def name_findings(root: etree._Element) -> list[Finding]:
    """Return repeated names and ids, and sheets and windows that don't match.

    Tableau tells sheet names apart ignoring case, and finds a sheet's window by its class
    and name, so each worksheet and dashboard needs exactly one window of its own class.
    """
    worksheets = names(root, "worksheets/worksheet")
    dashboards = names(root, "dashboards/dashboard")
    sheets = worksheets + dashboards
    messages = _duplicates("sheet or dashboard name", (n.lower() for n in sheets))
    messages += _duplicates("uuid", (s.get("uuid") for s in root.iter("simple-id")))
    messages += _duplicates("datasource", names(root, "datasources/datasource"))
    for datasource in root.findall("datasources/datasource"):
        messages += _duplicates("field", names(datasource, "column"))
    found = [Finding("problem", "name", "workbook", m) for m in messages]
    own = {("worksheet", n) for n in worksheets} | {
        ("dashboard", n) for n in dashboards
    }
    # A window without a class gets "", so the pairs stay sortable and match no sheet.
    windows = Counter(
        (w.get("class", ""), w.get("name", "")) for w in root.findall("windows/window")
    )
    found += [
        Finding("problem", "window", f"{c} {n!r}", "has no window")
        for c, n in sorted(own - windows.keys())
    ]
    found += [
        Finding("problem", "window", f"{c} {n!r}", f"has {k} windows")
        for (c, n), k in sorted(windows.items())
        if k > 1
    ]
    found += [
        Finding("problem", "window", "workbook", f"window without a sheet: {n}")
        for _, n in sorted(windows.keys() - own)
    ]
    thumbnails = set(names(root, "thumbnails/thumbnail")) - set(sheets)
    found += [
        Finding("problem", "thumbnail", "workbook", f"thumbnail without a sheet: {n}")
        for n in sorted(thumbnails)
    ]
    return found


def _position_problem(zone: etree._Element) -> str | None:
    """Return how a zone lies outside the dashboard; None when it lies on it."""
    try:
        x, y, w, h = (int(zone.get(name, "")) for name in ("x", "y", "w", "h"))
    except ValueError:
        return None  # the schema check reports it
    limit = _ZONE_MAX + _ZONE_ROUNDING
    if min(x, y, w, h) < 0 or x + w > limit or y + h > limit:
        return f"is outside the dashboard: {x=} {y=} {w=} {h=}"
    return None


def zone_findings(root: etree._Element, fields: Fields) -> list[Finding]:
    """Return zones with a repeated id, outside their dashboard, or with unknown sheets.

    Filter cards, parameter controls and legends also report an undeclared field. A
    legend or filter card among the dashboard's own zones is reported when its sheet
    has no zone there, hidden ones included: Tableau doesn't show it.
    """
    sheets = {s.get("name", ""): s for s in root.findall("worksheets/worksheet")}
    found = []
    for dashboard in root.findall("dashboards/dashboard"):
        owner = f"dashboard {dashboard.get('name')!r}"
        messages = []
        own_zones = dashboard.find("zones")
        on_board = {
            z.get("name")
            for z in (own_zones.iter("zone") if own_zones is not None else ())
            if z.get("name") and z.get("type-v2") in (None, "visual")
        }
        # A device layout repeats the ids of the dashboard's own zones.
        for collection in dashboard.iter("zones"):
            zones = list(collection.iter("zone"))
            messages += _duplicates("zone id", (z.get("id") for z in zones))
            for zone in zones:
                name, kind = zone.get("name"), zone.get("type-v2")
                at = f"zone {zone.get('id')}"
                if name and name not in sheets and kind in _SHEET_ZONES:
                    messages.append(f"{at} shows unknown sheet {name!r}")
                elif kind in {"filter", "paramctrl", "color", "size", "shape"}:
                    used = [sheets[name]] if name in sheets else sheets.values()
                    param = zone.get("param", "")
                    problem = use_problem(param, fields, column_instances(used))
                    if problem:
                        messages.append(f"{at} ({kind}): {problem}")
                if (
                    collection is own_zones
                    and kind in _SHEET_CONTROLS
                    and name in sheets
                    and name not in on_board
                ):
                    messages.append(
                        f"{at} ({kind}): sheet {name!r} isn't on the dashboard, so"
                        " Tableau doesn't show it; place the sheet on the dashboard"
                        " or remove the zone"
                    )
                if collection is own_zones and collection.get("is-pixels") != "true":
                    problem = _position_problem(zone)
                    if problem:
                        messages.append(f"{at} {problem}")
        found += [Finding("problem", "zone", owner, m) for m in messages]
    return found


def manifest_findings(root: etree._Element) -> list[Finding]:
    """Return a finding when new-format sorts lack their entry in the workbook's manifest.

    They need SortTagCleanup (or ManifestByVersion). Without it Tableau refuses to open
    the file, so one finding covers all such sorts.
    """
    if _declared(root, _SORT_ENTRY):
        return []
    found = sorted({str(element.tag) for element in root.iter(*_NEW_SORT_TAGS)})
    if not found:
        return []
    message = f"{_SORT_ENTRY} missing, needed by {', '.join(found)}"
    return [Finding("problem", "manifest", "workbook", message)]


def date_filter_findings(root: etree._Element) -> list[Finding]:
    """Return a finding per owner of a filter with period-type-v2 the manifest lacks.

    It needs ISO8601PeriodTypes (or ManifestByVersion); without it Tableau refuses to
    open the file.
    """
    if _declared(root, _DATE_ENTRY):
        return []
    owners = dict.fromkeys(
        _owner(filt)
        for filt in root.iter("filter")
        if filt.get("period-type-v2") is not None
    )
    message = f"period-type-v2 needs {_DATE_ENTRY} in the manifest"
    return [Finding("problem", "date-filter", owner, message) for owner in owners]


def simple_id_findings(root: etree._Element) -> list[Finding]:
    """Return a finding per id entry the manifest lacks while such ids exist.

    <simple-id> on worksheets and dashboards needs SheetIdentifierTracking, on windows
    WindowsPersistSimpleIdentifiers (or ManifestByVersion for both). One finding
    covers all ids of an entry.
    """
    return [
        Finding(
            "problem",
            "simple-id",
            "workbook",
            f"<simple-id> needs {entry} in the manifest",
        )
        for entry, paths in _ID_ENTRIES.items()
        if not _declared(root, entry) and any(root.find(p) is not None for p in paths)
    ]


def heatmap_findings(root: etree._Element) -> list[Finding]:
    """Return a finding when a Heatmap (Density) mark lacks its entry in the manifest.

    It needs Heatmap (or ManifestByVersion); without it Tableau refuses to open the
    file, so one finding covers all such marks.
    """
    if _declared(root, _HEATMAP_ENTRY):
        return []
    if not any(mark.get("class") == _HEATMAP_ENTRY for mark in root.iter("mark")):
        return []
    message = f"mark Heatmap (Density) needs {_HEATMAP_ENTRY} in the manifest"
    return [Finding("problem", "heatmap", "workbook", message)]


def range_size_findings(root: etree._Element) -> list[Finding]:
    """Return a finding per bound of a dashboard's own range <size> given only in half.

    A minimum or maximum with a width but no height, or the reverse, makes Tableau fail
    to show the dashboard. Device layout sizes are not checked.
    """
    found = []
    for dashboard in root.findall("dashboards/dashboard"):
        size = dashboard.find("size")
        if size is None or size.get("sizing-mode") != "range":
            continue
        owner = f"dashboard {dashboard.get('name')!r}"
        for bound in ("min", "max"):
            width, height = f"{bound}width", f"{bound}height"
            has_width = size.get(width) is not None
            if has_width != (size.get(height) is not None):
                have, lack = (width, height) if has_width else (height, width)
                message = f"range size has {have} without {lack}"
                found.append(Finding("problem", "dashboard-size", owner, message))
    return found
