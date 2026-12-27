"""Checks of a workbook's structure: schema, names and windows, zones, manifest."""

from collections import Counter
from collections.abc import Iterable
from functools import cache
from typing import Any

from lxml import etree

from .findings import Finding
from .read import SCHEMAS_DIR
from .references import Fields, _instances, _use_problem, names

NEWEST_SCHEMA = "twb_2026.3.0.xsd"

# Sort tags of the new format; Tableau opens them only when the manifest declares them
_NEW_SORT_TAGS = ("computed-sort", "manual-sort", "natural-sort", "alphabetic-sort")
_SORT_ENTRY = "SortTagCleanup"
_ALL_ENTRIES = "ManifestByVersion"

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


def schema_findings(root: etree._Element) -> list[Finding]:
    """Return the errors of the newest schema; it also accepts workbooks with version 18.1."""
    schema = _schema()
    schema.validate(root)
    error_log: Any = schema.error_log  # lxml-stubs doesn't know it is iterable
    return [
        Finding("problem", "schema", "workbook", f"line {error.line}: {error.message}")
        for error in error_log
    ]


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
    """Return zones with a repeated id, outside their dashboard, or with unknown sheets."""
    sheets = {s.get("name", ""): s for s in root.findall("worksheets/worksheet")}
    found = []
    for dashboard in root.findall("dashboards/dashboard"):
        owner = f"dashboard {dashboard.get('name')!r}"
        messages = []
        own_zones = dashboard.find("zones")
        # A device layout repeats the ids of the dashboard's own zones.
        for collection in dashboard.iter("zones"):
            zones = list(collection.iter("zone"))
            messages += _duplicates("zone id", (z.get("id") for z in zones))
            for zone in zones:
                name, kind = zone.get("name"), zone.get("type-v2")
                at = f"zone {zone.get('id')}"
                if name and name not in sheets and kind in _SHEET_ZONES:
                    messages.append(f"{at} shows unknown sheet {name!r}")
                elif kind in {"filter", "paramctrl"}:
                    used = [sheets[name]] if name in sheets else sheets.values()
                    param = zone.get("param", "")
                    problem = _use_problem(param, fields, _instances(used))
                    if problem:
                        messages.append(f"{at} ({kind}): {problem}")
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
    manifest = root.find("document-format-change-manifest")
    entries = {child.tag for child in manifest} if manifest is not None else set()
    if entries & {_SORT_ENTRY, _ALL_ENTRIES}:
        return []
    found = sorted({str(element.tag) for element in root.iter(*_NEW_SORT_TAGS)})
    if not found:
        return []
    message = f"{_SORT_ENTRY} missing, needed by {', '.join(found)}"
    return [Finding("problem", "manifest", "workbook", message)]
