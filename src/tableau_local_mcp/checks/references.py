"""Checks that what a workbook refers to exists: fields, datasources, sheets."""

import re
from collections.abc import Callable, Iterable
from urllib.parse import unquote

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
# Action params that hold sheet names, captions or a keyword, not fields
_NOT_FIELD_PARAMS = ("target", "sheet", "exclude", "field-captions", "special-fields")

# The namespace of Tableau's user: attributes, e.g. user:ui-builder on a set
_USER = "{http://www.tableausoftware.com/xml/user}"

# Derivations of a date part; Tableau draws no chart with one on Tooltip
_DATE_PARTS = frozenset(
    {
        "Month",
        "Month-Trunc",
        "Year",
        "Year-Trunc",
        "Quarter",
        "Quarter-Trunc",
        "Week",
        "Week-Trunc",
        "Day",
        "Day-Trunc",
    }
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


def column_instances(sheets: Iterable[etree._Element]) -> _Instances:
    """Return the field of each column instance of the sheets, by (datasource, name)."""
    return {
        (deps.get("datasource", ""), i.get("name", "")[1:-1]): i.get("column", "")
        for sheet in sheets
        for deps in sheet.iter("datasource-dependencies")
        for i in deps.findall("column-instance")
    }


def use_problem(ref: str, fields: Fields, instances: _Instances) -> str | None:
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
    pages = sheet.findall("table/pages") + sheet.findall("table/pages/column")
    texts += [("pages", e.text or "") for e in pages]
    return [(kind, ref) for kind, text in texts for ref in _REF.findall(text)]


def _bare_problem(
    name: str, datasource: str, fields: Fields, instances: _Instances
) -> str | None:
    """Return what is wrong with a field named without its datasource; None if fine.

    The name has no outer brackets. It is fine as a field of the datasource, as the
    name of a column instance of that datasource, or as a field Tableau provides.
    """
    if (
        _is_built_in(name)
        or name in fields.get(datasource, set())
        or (datasource, name) in instances
    ):
        return None
    return f"[{name}] is used but not declared"


def _level_problems(
    element: etree._Element, datasource: str, fields: Fields, instances: _Instances
) -> list[str]:
    """Return what is wrong with the levels of the groupfilters in an element."""
    problems = (
        _bare_problem(_unbracket(g.get("level", "")), datasource, fields, instances)
        for g in element.iter("groupfilter")
        if g.get("level") is not None
    )
    return [problem for problem in problems if problem]


def _unbracket(name: str) -> str:
    """Return a [name] without its outer brackets; any other text as it is."""
    return name[1:-1] if name.startswith("[") and name.endswith("]") else name


def sheet_findings(root: etree._Element, fields: Fields) -> list[Finding]:
    """Return the uses of unknown fields on shelves and in filters, sorts and encodings."""
    found = []
    for sheet in root.findall("worksheets/worksheet"):
        owner = f"worksheet {sheet.get('name')!r}"
        instances = column_instances([sheet])
        for kind, ref in _sheet_refs(sheet):
            problem = use_problem(ref, fields, instances)
            if problem:
                found.append(Finding("problem", kind, owner, problem))
        for filt in sheet.iter("filter"):
            datasource, _, name = filt.get("column", "")[1:-1].partition("].[")
            # A filter on an unknown datasource is found by its column.
            if name and datasource in fields:
                problems = _level_problems(filt, datasource, fields, instances)
                found += [Finding("problem", "filter", owner, p) for p in problems]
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


def _columns_where(
    root: etree._Element, test: Callable[[etree._Element], bool]
) -> Fields:
    """Return the bracketed names of each top-level datasource's columns that pass test."""
    return {
        datasource.get("name", ""): {
            column.get("name", "")
            for column in datasource.findall("column")
            if test(column)
        }
        for datasource in root.findall("datasources/datasource")
    }


def _hidden_uses(sheet: etree._Element, hidden: Fields) -> list[str]:
    """Return the hidden columns a sheet shows, each once, in the order found.

    A sheet shows the fields of its shelves, filters, sorts, encodings and pages, read
    through its column instances, and, when it shows Measure Values, the measures
    behind them: its quantitative column instances. A field that only sits in the
    dependencies, as a group's grouped field or a calculation's input, isn't shown.
    """
    instances = column_instances([sheet])
    shown: dict[tuple[str, str], None] = {}
    measure_values = False
    for _, ref in _sheet_refs(sheet):
        datasource, _, name = ref[1:-1].partition("].[")
        if not name:
            continue
        measure_values |= name == "Multiple Values"
        shown[(datasource, instances.get((datasource, name), f"[{name}]"))] = None
    if measure_values:
        for deps in sheet.iter("datasource-dependencies"):
            for instance in deps.findall("column-instance[@type='quantitative']"):
                shown[(deps.get("datasource", ""), instance.get("column", ""))] = None
    return [
        column for datasource, column in shown if column in hidden.get(datasource, ())
    ]


def _is_group(column: etree._Element) -> bool:
    """Return whether a column is a group: Tableau writes it as a categorical bin."""
    return column.find("calculation[@class='categorical-bin']") is not None


def field_form_findings(root: etree._Element) -> list[Finding]:
    """Return hidden fields used on sheets, sets named like a field and groups behind none:.

    Tableau shows an empty sheet for a hidden field on it and for a group used through
    a column instance, and hides a set that has the name of a column.
    """
    hidden = _columns_where(root, lambda column: column.get("hidden") == "true")
    groups = _columns_where(root, _is_group)
    found = []
    for sheet in root.findall("worksheets/worksheet"):
        owner = f"worksheet {sheet.get('name')!r}"
        found += [
            Finding(
                "problem",
                "hidden-field",
                owner,
                f"{column} is hidden but used on the sheet",
            )
            for column in _hidden_uses(sheet, hidden)
        ]
        for (ds_name, name), column in column_instances([sheet]).items():
            if column in groups.get(ds_name, ()):
                message = f"group {column} is used as [{name}]"
                found.append(Finding("problem", "group-form", owner, message))
    for datasource in root.findall("datasources/datasource"):
        owner = f"datasource {datasource.get('caption') or datasource.get('name')!r}"
        columns = set(names(datasource, "column"))
        for group in datasource.findall("group"):
            set_name = group.get("name", "")
            is_set = group.get(f"{_USER}ui-builder") == "filter-group"
            if is_set and set_name in columns:
                message = f"set {set_name} has the name of a field"
                found.append(Finding("problem", "set-name", owner, message))
    return found


def _dependencies(
    sheet: etree._Element, tag: str
) -> dict[tuple[str, str], etree._Element]:
    """Return the elements of a tag in a sheet's dependencies, by (datasource, name)."""
    return {
        (deps.get("datasource", ""), element.get("name", "")): element
        for deps in sheet.iter("datasource-dependencies")
        for element in deps.findall(tag)
    }


def _is_bin(column: etree._Element) -> bool:
    """Return whether a column is a bin: it has a calculation of class bin."""
    return column.find("calculation[@class='bin']") is not None


def _unsupported(what: str, name: str) -> tuple[str, str]:
    """Return the tooltip-unsupported finding of a field of a kind Tableau can't draw."""
    message = f"{what} [{name}] is on Tooltip, where Tableau draws no chart for it"
    return "tooltip-unsupported", message


def _tooltip_problems(sheet: etree._Element) -> list[tuple[str, str]]:
    """Return (kind, message) for each Tooltip field Tableau draws as an empty sheet.

    A bin, a set, a date part, a measure without aggregation and a group named directly
    are tooltip-unsupported: no notation works for them. A dimension other than a bin
    used through derivation None is tooltip-dimension, as its attr: works. A group used
    through a column instance is left to group-form, which reports it already. The
    fields are read from the sheet's copies, in the order of the Tooltip fields.
    """
    copies = _dependencies(sheet, "column")
    instances = _dependencies(sheet, "column-instance")
    found = []
    for tip in sheet.iterfind(".//pane/encodings/tooltip"):
        ds_name, _, name = tip.get("column", "")[1:-1].partition("].[")
        inst = instances.get((ds_name, f"[{name}]"))
        column = inst.get("column", "") if inst is not None else f"[{name}]"
        col = copies.get((ds_name, column))
        is_group = col is not None and _is_group(col)
        if inst is None:
            if is_group:
                found.append(_unsupported("group", name))
            continue
        if is_group:
            continue
        derivation = inst.get("derivation")
        role = col.get("role") if col is not None else None
        if col is not None and _is_bin(col):
            found.append(_unsupported("bin", name))
        elif derivation == "InOut":
            found.append(_unsupported("set", name))
        elif derivation in _DATE_PARTS:
            found.append(_unsupported("date part", name))
        elif derivation == "None" and role == "measure":
            found.append(_unsupported("measure without aggregation", name))
        elif derivation == "None" and role == "dimension":
            message = f"dimension [{name}] is on Tooltip without aggregation"
            found.append(("tooltip-dimension", message))
    return found


def tooltip_findings(root: etree._Element) -> list[Finding]:
    """Return the fields on Tooltip that Tableau draws as an empty sheet."""
    found = []
    for sheet in root.findall("worksheets/worksheet"):
        owner = f"worksheet {sheet.get('name')!r}"
        found += [
            Finding("problem", kind, owner, message)
            for kind, message in _tooltip_problems(sheet)
        ]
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


def datasource_filter_findings(root: etree._Element, fields: Fields) -> list[Finding]:
    """Return the datasource filters on a field, or with a level, the datasource lacks.

    A datasource filter names its field without the datasource; a level may also be
    a column instance of a worksheet.
    """
    instances = column_instances(root.findall("worksheets/worksheet"))
    found = []
    for datasource in root.findall("datasources/datasource"):
        name = datasource.get("name", "")
        owner = f"datasource {datasource.get('caption') or name!r}"
        for filt in datasource.findall("filter[@column]"):
            column = _unbracket(filt.get("column", ""))
            problem = _bare_problem(column, name, fields, {})
            problems = [problem] if problem else []
            problems += _level_problems(filt, name, fields, instances)
            found += [
                Finding("problem", "datasource-filter", owner, p) for p in problems
            ]
    return found


def set_findings(root: etree._Element, fields: Fields) -> list[Finding]:
    """Return the levels of sets and groups that their datasource lacks."""
    instances = column_instances(root.findall("worksheets/worksheet"))
    found = []
    for datasource in root.findall("datasources/datasource"):
        name = datasource.get("name", "")
        for group in datasource.findall("group"):
            owner = f"field {group.get('caption') or group.get('name')!r}"
            problems = _level_problems(group, name, fields, instances)
            found += [Finding("problem", "set", owner, p) for p in problems]
    return found


def _action_field_problems(
    action: etree._Element, fields: Fields, instances: _Instances
) -> list[str]:
    """Return what is wrong with the [datasource].[field] chains of an action.

    They are read from the percent-decoded link and from the params that don't hold
    sheet names or captions. A placeholder without a datasource (<Product>) is a
    caption and is not checked.
    """
    texts = [unquote(link.get("expression", "")) for link in action.iter("link")]
    texts += [
        param.get("value", "")
        for param in action.iter("param")
        if param.get("name") not in _NOT_FIELD_PARAMS
    ]
    problems = (
        use_problem(ref, fields, instances)
        for text in texts
        for ref in _REF.findall(text)
        if "].[" in ref
    )
    return [problem for problem in problems if problem]


def _link_sheets(action: etree._Element) -> set[str]:
    """Return the decoded sheet or dashboard names between tsl: and ? of the links."""
    expressions = [link.get("expression", "") for link in action.iter("link")]
    return {
        unquote(e[len("tsl:") : e.index("?")])
        for e in expressions
        if e.startswith("tsl:") and "?" in e
    }


def action_findings(root: etree._Element, fields: Fields) -> list[Finding]:
    """Return the sheets, dashboards and fields that actions name but that don't exist.

    Sources, targets and excluded sheets are checked for the workbook's actions; the
    fields and the target of a tsl: link also for the actions of datasources. Those get
    the kind `datasource-action`, which has no repair hint: remove_action
    removes only the workbook's actions.
    """
    sheets = set(names(root, "worksheets/worksheet"))
    dashboards = set(names(root, "dashboards/dashboard"))
    uuids = {s.get("uuid", "") for s in root.iter("simple-id")}
    instances = column_instances(root.findall("worksheets/worksheet"))
    actions = [(a, True) for a in root.findall("actions/*")]
    actions += [(a, False) for a in root.findall("datasources/datasource/actions/*")]
    found = []
    for action, in_workbook in actions:
        unknown = _link_sheets(action) - sheets - dashboards
        if in_workbook:
            unknown |= _unknown_sheets(action, sheets, dashboards, uuids)
        owner = f"action {action.get('caption') or action.get('name')!r}"
        kind = "action" if in_workbook else "datasource-action"
        messages = [
            f"unknown sheet or dashboard {name!r}"
            for name in sorted(name for name in unknown if name)
        ]
        messages += _action_field_problems(action, fields, instances)
        found += [Finding("problem", kind, owner, m) for m in messages]
    return found


def _unknown_sheets(
    action: etree._Element, sheets: set[str], dashboards: set[str], uuids: set[str]
) -> set[str]:
    """Return the sources, targets and excluded sheets of an action that don't exist."""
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
        if param.get("name") == "sheet" and action.tag == "nav-action":
            unknown |= {value} - sheets - dashboards
        # The list is comma-separated, so a name with a comma can't be told apart.
        if param.get("name") == "exclude" and not any("," in s for s in sheets):
            unknown |= set(value.split(",")) - sheets
    return unknown
