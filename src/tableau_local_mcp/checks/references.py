"""Checks that what a workbook refers to exists: fields, datasources, sheets."""

import re
from collections.abc import Iterable

from lxml import etree

from .findings import Finding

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
_SORT_TAGS = (
    "computed-sort",
    "manual-sort",
    "natural-sort",
    "alphabetic-sort",
    "sort",
    "shelf-sort-v2",
)

Fields = dict[str, set[str]]
_Instances = dict[tuple[str, str], str]


def names(root: etree._Element, path: str) -> list[str]:
    """Return the name attribute of each element at path, "" when it has none."""
    return [element.get("name", "") for element in root.findall(path)]


def fields_by_datasource(root: etree._Element) -> Fields:
    """Return the field names (no outer brackets) that each top-level datasource defines."""
    fields: Fields = {}
    for datasource in root.findall("datasources/datasource"):
        own = {name[1:-1] for name in names(datasource, "column")}
        own |= {name[1:-1] for name in names(datasource, "group")}
        own |= {(n.text or "")[1:-1] for n in datasource.iter("local-name")}
        # A table itself, as counted by "Orders (Count)"
        own |= {
            f"__tableau_internal_object_id__].[{o.get('id')}"
            for o in datasource.findall("object-graph/objects/object")
        }
        fields[datasource.get("name", "")] = own
    return fields


def _is_built_in(name: str) -> bool:
    """Return whether Tableau provides the field itself, without a definition in the workbook."""
    return name in {":Measure Names", "Multiple Values"} or name.endswith("(generated)")


def _instances(sheets: Iterable[etree._Element]) -> _Instances:
    """Return the field of each column instance of the sheets, by (datasource, name)."""
    return {
        (deps.get("datasource", ""), i.get("name", "")[1:-1]): i.get("column", "")
        for sheet in sheets
        for deps in sheet.iter("datasource-dependencies")
        for i in deps.findall("column-instance")
    }


def _use_problem(ref: str, fields: Fields, instances: _Instances) -> str | None:
    """Return what is wrong with a [datasource].[field] a sheet or zone uses; None if fine."""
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


def _sheet_refs(sheet: etree._Element) -> list[tuple[str, str]]:
    """Return (kind, field) for the fields of a sheet's shelves, filters, sorts, encodings."""
    texts = [
        ("filter", e.text or "") for e in sheet.iterfind("table/view/slices/column")
    ]
    tagged = [("filter", e) for e in sheet.iter("filter")]
    tagged += [("sort", e) for e in sheet.iter(*_SORT_TAGS)]
    tagged += [("encoding", e) for e in sheet.iterfind(".//encodings/*")]
    texts += [
        (kind, e.get(name, "")) for kind, e in tagged for name in _FIELD_ATTRIBUTES
    ]
    texts += [("shelf", e.text or "") for e in sheet.iter("rows", "cols")]
    return [(kind, ref) for kind, text in texts for ref in _REF.findall(text)]


def sheet_findings(root: etree._Element, fields: Fields) -> list[Finding]:
    """Return the uses of unknown fields on shelves and in filters, sorts and encodings."""
    found = []
    for sheet in root.findall("worksheets/worksheet"):
        owner = f"worksheet {sheet.get('name')!r}"
        instances = _instances([sheet])
        for kind, ref in _sheet_refs(sheet):
            problem = _use_problem(ref, fields, instances)
            if problem:
                found.append(Finding("problem", kind, owner, problem))
        for shelf in sheet.iter("rows", "cols"):
            rest = _REF.sub("", shelf.text or "").strip(_SHELF_OPERATORS)
            if rest:
                message = f"{shelf.tag} holds {rest!r} beside fields"
                found.append(Finding("problem", "shelf", owner, message))
        for (datasource, name), column in instances.items():
            base = column[1:-1]
            if datasource not in fields:
                message = f"unknown datasource [{datasource}]"
            elif base not in fields[datasource] and not _is_built_in(base):
                message = f"[{name}] is based on unknown field {column}"
            else:
                continue
            found.append(Finding("problem", "column-instance", owner, message))
    return found


def formula_findings(root: etree._Element, fields: Fields) -> list[Finding]:
    """Return the formulas, bins and groups that refer to an unknown internal name.

    They must refer to fields by an internal name that exists, not by caption.
    """
    found = []
    for datasource in root.findall("datasources/datasource"):
        own = fields[datasource.get("name", "")]
        for column in datasource.findall("column"):
            owner = f"field {column.get('caption') or column.get('name')!r}"
            messages = []
            refs = [c.get("column", "") for c in column.findall("calculation[@column]")]
            for calculation in column.findall("calculation[@formula]"):
                formula = calculation.get("formula", "")
                tokens = _FORMULA_TOKEN.finditer(formula)
                refs += [t["ref"] for t in tokens if t["ref"]]
                rest = _FORMULA_TOKEN.sub(" ", formula)
                if "[" in rest or "]" in rest:
                    messages.append(f"has an unmatched bracket: {formula!r}")
            for ref in refs:
                if ref[1:-1] in own or _is_built_in(ref[1:-1]):
                    continue
                other, _, name = ref[1:-1].partition("].[")
                if name and other not in fields:
                    messages.append(f"uses unknown datasource [{other}]")
                elif not name or name not in fields[other]:
                    messages.append(f"uses unknown field {ref}")
            found += [Finding("problem", "formula", owner, m) for m in messages]
    return found


def action_findings(root: etree._Element) -> list[Finding]:
    """Return the sheets and dashboards that actions name but that don't exist."""
    sheets = set(names(root, "worksheets/worksheet"))
    dashboards = set(names(root, "dashboards/dashboard"))
    uuids = {s.get("uuid", "") for s in root.iter("simple-id")}
    found = []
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
        owner = f"action {action.get('caption') or action.get('name')!r}"
        found += [
            Finding("problem", "action", owner, f"unknown sheet or dashboard {name!r}")
            for name in sorted(name for name in unknown if name)
        ]
    return found
