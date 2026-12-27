"""Check a saved workbook without the server's own code.

The LLM test sessions (LLM_TEST_PLAN.md) judge a result with this instead of the tool's reply.
It shares no code with src/, so a bug in a server helper can't hide itself here.
"""

import re
import zipfile
import zlib
from collections import Counter
from collections.abc import Iterable
from functools import cache
from pathlib import Path
from typing import Any

from lxml import etree

SCHEMAS_DIR = Path(__file__).parents[1] / "src" / "tableau_local_mcp" / "schemas"
NEWEST_SCHEMA = "twb_2026.3.0.xsd"

# [field], [datasource].[field] or longer; a "]" inside a name is written "]]".
_NAME = r"\[(?:[^\]]|\]\])+\]"
_REF = re.compile(rf"{_NAME}(?:\.{_NAME})*")
# Strings and comments come first: brackets in them are text, and quotes in a [name] are part
# of the name, so all of them must be found in one scan.
_FORMULA_TOKEN = re.compile(
    rf"\"[^\"]*\"|'[^']*'|//[^\r\n]*|/\*.*?\*/|(?P<ref>{_REF.pattern})", re.DOTALL
)
# What Tableau writes between the fields of a shelf
_SHELF_OPERATORS = "()+*/ \t\r\n"

# Attributes that hold a field in the filters, sorts and encodings of a sheet
_FIELD_ATTRIBUTES = ("column", "using", "dimension-to-sort", "measure-to-sort-by")
_FIELD_TAGS = (
    "filter",
    "computed-sort",
    "manual-sort",
    "natural-sort",
    "alphabetic-sort",
    "sort",
    "shelf-sort-v2",
)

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

# What a damaged file raises while it is unzipped and parsed
_UNREADABLE = (
    OSError,
    EOFError,
    ValueError,
    RuntimeError,
    zipfile.BadZipFile,
    zlib.error,
    etree.XMLSyntaxError,
)

_Fields = dict[str, set[str]]
_Instances = dict[tuple[str, str], str]


def read_twb(path: Path) -> bytes:
    """Return the workbook XML of a .twb or .twbx."""
    if path.suffix.lower() != ".twbx":
        return path.read_bytes()
    with zipfile.ZipFile(path) as archive:
        names = [n for n in archive.namelist() if n.lower().endswith(".twb")]
        if len(names) != 1:
            raise ValueError(f"the archive must hold one .twb, found {names}")
        return archive.read(names[0])


@cache
def _schema() -> etree.XMLSchema:
    """Load the newest schema, pointing its imports without a location to our stand-ins."""
    xsd = etree.parse(str(SCHEMAS_DIR / "tableau" / NEWEST_SCHEMA))
    stand_ins = {
        "http://www.tableausoftware.com/xml/user": "user.xsd",
        "http://www.w3.org/XML/1998/namespace": "xml.xsd",
    }
    for element in xsd.getroot().findall("{http://www.w3.org/2001/XMLSchema}import"):
        stand_in = SCHEMAS_DIR / stand_ins[element.get("namespace", "")]
        element.set("schemaLocation", stand_in.as_uri())
    return etree.XMLSchema(xsd)


def _schema_problems(root: etree._Element) -> list[str]:
    """Validate against the newest schema; it also accepts workbooks with version 18.1."""
    schema = _schema()
    schema.validate(root)
    error_log: Any = schema.error_log  # lxml-stubs doesn't know it is iterable
    return [f"schema: line {error.line}: {error.message}" for error in error_log]


def _duplicates(kind: str, values: Iterable[str | None]) -> list[str]:
    counts = Counter(value for value in values if value)
    return [f"duplicate {kind}: {value}" for value, n in counts.items() if n > 1]


def _names(root: etree._Element, path: str) -> list[str]:
    return [element.get("name", "") for element in root.findall(path)]


def _name_problems(root: etree._Element) -> list[str]:
    """Names and ids that must be unique, and sheets and windows that belong together.

    Tableau tells sheet names apart ignoring case, and finds a sheet's window by its class
    and name, so each worksheet and dashboard needs exactly one window of its own class.
    """
    worksheets = _names(root, "worksheets/worksheet")
    dashboards = _names(root, "dashboards/dashboard")
    sheets = worksheets + dashboards
    problems = _duplicates("sheet or dashboard name", (n.lower() for n in sheets))
    problems += _duplicates("uuid", (s.get("uuid") for s in root.iter("simple-id")))
    problems += _duplicates("datasource", _names(root, "datasources/datasource"))
    for datasource in root.findall("datasources/datasource"):
        problems += _duplicates("field", _names(datasource, "column"))
    own = {("worksheet", n) for n in worksheets} | {
        ("dashboard", n) for n in dashboards
    }
    # A window without a class gets "", so the pairs stay sortable and match no sheet.
    windows = Counter(
        (w.get("class", ""), w.get("name", "")) for w in root.findall("windows/window")
    )
    problems += [f"no window for sheet: {n}" for _, n in sorted(own - windows.keys())]
    problems += [
        f"{k} windows for sheet: {n}" for (_, n), k in sorted(windows.items()) if k > 1
    ]
    problems += [
        f"window without a sheet: {n}" for _, n in sorted(windows.keys() - own)
    ]
    thumbnails = set(_names(root, "thumbnails/thumbnail")) - set(sheets)
    problems += [f"thumbnail without a sheet: {n}" for n in sorted(thumbnails)]
    return problems


def _fields_by_datasource(root: etree._Element) -> _Fields:
    """Field names (without the outer brackets) that each top-level datasource defines."""
    fields: _Fields = {}
    for datasource in root.findall("datasources/datasource"):
        names = {name[1:-1] for name in _names(datasource, "column")}
        names |= {name[1:-1] for name in _names(datasource, "group")}
        names |= {(n.text or "")[1:-1] for n in datasource.iter("local-name")}
        # A table itself, as counted by "Orders (Count)"
        names |= {
            f"__tableau_internal_object_id__].[{o.get('id')}"
            for o in datasource.findall("object-graph/objects/object")
        }
        fields[datasource.get("name", "")] = names
    return fields


def _is_built_in(name: str) -> bool:
    """Tell whether Tableau provides the field itself, without a definition in the workbook."""
    return name in {":Measure Names", "Multiple Values"} or name.endswith("(generated)")


def _instances(sheets: Iterable[etree._Element]) -> _Instances:
    """Map (datasource, instance name) of the sheets' column instances to their field."""
    return {
        (deps.get("datasource", ""), i.get("name", "")[1:-1]): i.get("column", "")
        for sheet in sheets
        for deps in sheet.iter("datasource-dependencies")
        for i in deps.findall("column-instance")
    }


def _use_problem(ref: str, fields: _Fields, instances: _Instances) -> str | None:
    """Check one [datasource].[field] used by a sheet or zone; None means it is fine."""
    datasource, _, name = ref[1:-1].partition("].[")
    if not name:
        return f"{ref!r} is not a [datasource].[field] reference"
    if datasource not in fields:
        return f"unknown datasource [{datasource}]"
    if (
        _is_built_in(name)
        or (datasource, name) in instances
        or name in fields[datasource]
    ):
        return None
    return f"[{name}] is used but not declared"


def _sheet_refs(sheet: etree._Element) -> list[str]:
    """List the fields a sheet uses on its shelves and in its filters, sorts and encodings."""
    texts = [e.text or "" for e in sheet.iterfind("table/view/slices/column")]
    elements = [*sheet.iter(*_FIELD_TAGS), *sheet.iterfind(".//encodings/*")]
    texts += [e.get(name, "") for e in elements for name in _FIELD_ATTRIBUTES]
    texts += [e.text or "" for e in sheet.iter("rows", "cols")]
    return [ref for text in texts for ref in _REF.findall(text)]


def _sheet_problems(root: etree._Element, fields: _Fields) -> list[str]:
    """Shelves, filters, sorts and encodings must use fields that exist."""
    problems = []
    for sheet in root.findall("worksheets/worksheet"):
        where = f"worksheet {sheet.get('name')!r}"
        instances = _instances([sheet])
        for ref in _sheet_refs(sheet):
            problem = _use_problem(ref, fields, instances)
            if problem:
                problems.append(f"{where}: {problem}")
        for shelf in sheet.iter("rows", "cols"):
            rest = _REF.sub("", shelf.text or "").strip(_SHELF_OPERATORS)
            if rest:
                problems.append(f"{where}: {shelf.tag} holds {rest!r} beside fields")
        for (datasource, name), column in instances.items():
            base = column[1:-1]
            if datasource not in fields:
                problems.append(f"{where}: unknown datasource [{datasource}]")
            elif base not in fields[datasource] and not _is_built_in(base):
                problems.append(f"{where}: [{name}] is based on unknown field {column}")
    return problems


def _formula_problems(root: etree._Element, fields: _Fields) -> list[str]:
    """Formulas, bins and groups must refer to fields by an internal name that exists."""
    problems = []
    for datasource in root.findall("datasources/datasource"):
        own = fields[datasource.get("name", "")]
        for column in datasource.findall("column"):
            where = f"formula of {column.get('caption') or column.get('name')!r}"
            refs = [c.get("column", "") for c in column.findall("calculation[@column]")]
            for calculation in column.findall("calculation[@formula]"):
                formula = calculation.get("formula", "")
                tokens = _FORMULA_TOKEN.finditer(formula)
                refs += [t["ref"] for t in tokens if t["ref"]]
                rest = _FORMULA_TOKEN.sub(" ", formula)
                if "[" in rest or "]" in rest:
                    problems.append(f"{where} has an unmatched bracket: {formula!r}")
            for ref in refs:
                if ref[1:-1] in own or _is_built_in(ref[1:-1]):
                    continue
                other, _, name = ref[1:-1].partition("].[")
                if name and other not in fields:
                    problems.append(f"{where} uses unknown datasource [{other}]")
                elif not name or name not in fields[other]:
                    problems.append(f"{where} uses unknown field {ref}")
    return problems


def _position_problem(zone: etree._Element) -> str | None:
    """Check that a zone lies on the dashboard; None means it does."""
    try:
        x, y, w, h = (int(zone.get(name, "")) for name in ("x", "y", "w", "h"))
    except ValueError:
        return None  # the schema check reports it
    limit = _ZONE_MAX + _ZONE_ROUNDING
    if min(x, y, w, h) < 0 or x + w > limit or y + h > limit:
        return f"is outside the dashboard: {x=} {y=} {w=} {h=}"
    return None


def _zone_problems(root: etree._Element, fields: _Fields) -> list[str]:
    """Dashboard zones need unique ids, a place on the dashboard, and existing sheets."""
    sheets = {s.get("name", ""): s for s in root.findall("worksheets/worksheet")}
    problems = []
    for dashboard in root.findall("dashboards/dashboard"):
        where = f"dashboard {dashboard.get('name')!r}"
        own_zones = dashboard.find("zones")
        # A device layout repeats the ids of the dashboard's own zones.
        for collection in dashboard.iter("zones"):
            zones = list(collection.iter("zone"))
            ids = _duplicates("zone id", (z.get("id") for z in zones))
            problems += [f"{where}: {problem}" for problem in ids]
            for zone in zones:
                name, kind = zone.get("name"), zone.get("type-v2")
                at = f"{where}: zone {zone.get('id')}"
                if name and name not in sheets and kind in _SHEET_ZONES:
                    problems.append(f"{at} shows unknown sheet {name!r}")
                elif kind in {"filter", "paramctrl"}:
                    used = [sheets[name]] if name in sheets else sheets.values()
                    param = zone.get("param", "")
                    problem = _use_problem(param, fields, _instances(used))
                    if problem:
                        problems.append(f"{at} ({kind}): {problem}")
                if collection is own_zones and collection.get("is-pixels") != "true":
                    problem = _position_problem(zone)
                    if problem:
                        problems.append(f"{at} {problem}")
    return problems


def _action_problems(root: etree._Element) -> list[str]:
    """Actions must name sheets and dashboards that exist."""
    sheets = set(_names(root, "worksheets/worksheet"))
    dashboards = set(_names(root, "dashboards/dashboard"))
    uuids = {s.get("uuid", "") for s in root.iter("simple-id")}
    problems = []
    for action in root.findall("actions/*"):
        sources = action.findall("source")
        excluded = action.findall("source/exclude-sheet")
        unknown = {s.get("worksheet", "") for s in sources} - sheets
        unknown |= {s.get("dashboard", "") for s in sources} - dashboards
        unknown |= {s.get("name", "") for s in excluded} - sheets
        params = action.findall("params/param")
        for command in action.findall("command"):
            # The target of tsl-navigate is a browser window.
            if command.get("command") != "tsc:tsl-navigate":
                params += command.findall("param")
        for param in params:
            value = param.get("value", "")
            if param.get("name") == "target":
                unknown |= {value} - sheets - dashboards - uuids
            # The list is comma-separated, so a name with a comma can't be told apart.
            if param.get("name") == "exclude" and not any("," in s for s in sheets):
                unknown |= set(value.split(",")) - sheets
        where = f"action {action.get('caption') or action.get('name')!r}"
        problems += [
            f"{where}: unknown sheet or dashboard {name!r}"
            for name in sorted(name for name in unknown if name)
        ]
    return problems


def _manifest_problems(root: etree._Element) -> list[str]:
    """New-format sorts need SortTagCleanup (or ManifestByVersion) in the workbook's manifest.

    Without the entry Tableau refuses to open the file, so one message covers all such sorts.
    """
    manifest = root.find("document-format-change-manifest")
    entries = {child.tag for child in manifest} if manifest is not None else set()
    if entries & {_SORT_ENTRY, _ALL_ENTRIES}:
        return []
    found = sorted({str(element.tag) for element in root.iter(*_NEW_SORT_TAGS)})
    if not found:
        return []
    return [f"manifest: {_SORT_ENTRY} missing, needed by {', '.join(found)}"]


def _package_problems(path: Path, original: Path | None) -> list[str]:
    """Check the archive; a save may change the .twb only, not the original's other entries."""
    with zipfile.ZipFile(path) as new:
        broken = new.testzip()
        if broken:
            return [f"package: broken entry {broken}"]
        problems = _duplicates("package entry", new.namelist())
        after = {i.filename: i.CRC for i in new.infolist()}
    if original is None or original.suffix.lower() != ".twbx":
        return problems
    with zipfile.ZipFile(original) as old:
        before = {i.filename: i.CRC for i in old.infolist()}
    return problems + [
        f"package: entry {name} added, removed or changed"
        for name in sorted(before.keys() | after.keys())
        if not name.lower().endswith(".twb") and before.get(name) != after.get(name)
    ]


def check_workbook(path: Path, original: Path | None = None) -> list[str]:
    """Return the problems found in a workbook, one text each; an empty list means none.

    With original, a .twbx is also compared with the file it was made from.
    """
    problems = []
    try:
        if path.suffix.lower() == ".twbx":
            problems = _package_problems(path, original)
        # huge_tree: thumbnails can exceed the parser's default text limit.
        parser = etree.XMLParser(huge_tree=True, resolve_entities=False)
        root = etree.fromstring(read_twb(path), parser)
    except _UNREADABLE as error:
        return [*problems, f"can't read the file: {type(error).__name__}: {error}"]
    fields = _fields_by_datasource(root)
    problems += _schema_problems(root) + _name_problems(root)
    problems += _sheet_problems(root, fields) + _formula_problems(root, fields)
    problems += _zone_problems(root, fields) + _action_problems(root)
    problems += _manifest_problems(root)
    return list(dict.fromkeys(problems))
