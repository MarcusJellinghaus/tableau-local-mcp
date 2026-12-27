"""The Markdown of the command ``describe``: the full description of a workbook.

One item per line and never cut, in a stable order (file order where the order is
part of the design, else by name), so that a diff of two descriptions shows only
real changes.
"""

from collections import Counter
from collections.abc import Callable

from lxml import etree

from tableau_local_mcp.datasource_info import _read_datasource
from tableau_local_mcp.describe.datasources import (
    CalcInfo,
    FieldInfo,
    ParameterInfo,
    SetInfo,
    _connection_text,
    _datasource_names,
    _read_calcs,
    _read_custom_sql,
    _read_fields,
    _read_parameters,
    _read_sets,
)
from tableau_local_mcp.describe.markdown_sheets import (
    Instances,
    T,
    _actions_section,
    _dashboard_section,
    _datasource_filter_lines,
    _sorted_by_name,
    _unquoted,
    _worksheet_section,
)
from tableau_local_mcp.field_reading import _instance_columns
from tableau_local_mcp.formula_fields import _shown_formula
from tableau_local_mcp.formula_text import _unbracket

_PARAMETERS = "Parameters"


def _labels(
    items: list[T], name: Callable[[T], str], internal: Callable[[T], str]
) -> dict[int, str]:
    """Name each item, adding the internal name when several items share a name.

    Returns:
        id(item) -> ``name``, or ``name (internal name)`` for a repeated name.
    """
    counts = Counter(name(item) for item in items)
    return {
        id(item): f"{name(item)} ({internal(item)})"
        if counts[name(item)] > 1
        else name(item)
        for item in items
    }


def _section(heading: str, lines: list[str]) -> list[str]:
    """Put a heading, set apart by a blank line, above the lines.

    Returns:
        The blank line, the heading and the lines; [] without lines.
    """
    return ["", heading, *lines] if lines else []


def _field_line(field: FieldInfo) -> str:
    """Write one field with its role, type and number format.

    Returns:
        ``- <label>: [calculated ]<role>, <type>[, format "<format>"]``.
    """
    role = f"calculated {field.role}" if field.calculated else field.role
    parts = [role, field.datatype]
    if field.number_format:
        parts.append(f'format "{field.number_format}"')
    return f"- {field.label}: {', '.join(parts)}"


def _calc_lines(root: etree._Element, ds: etree._Element, calc: CalcInfo) -> list[str]:
    """Write one calculated field, bin or group under its own heading.

    Returns:
        The ``####`` heading, the type line and, for a calculated field, the formula
        as a code block.
    """
    parts = [calc.datatype]
    if calc.kind != "calculated":
        parts.append(f"{calc.kind} of {calc.source}")
    if calc.bin_size:
        parts.append(_shown_formula(root, ds, calc.bin_size))
    lines = [f"#### {calc.label}", f"- {', '.join(parts)}"]
    if calc.kind == "calculated":
        lines += ["```", calc.formula, "```"]
    return lines


def _set_text(root: etree._Element, ds: etree._Element, s: SetInfo) -> str:
    """Say what a set is made of; references by caption.

    Returns:
        ``manual``, ``top N of <field> by <ranking>``, ``bin of <field>, size <size>``
        or the set's function.
    """
    if s.members is not None:
        return "manual, also holds ranges" if s.mixed else "manual"
    if s.form in ("top", "bottom"):
        field = _unbracket(_shown_formula(root, ds, s.field))
        by_field = _shown_formula(root, ds, s.by_field)
        return f"{s.form} {s.count} of {field} by {by_field}"
    if s.form == "bin":
        field = _unbracket(_shown_formula(root, ds, s.field))
        return f"bin of {field}, size {_shown_formula(root, ds, s.size)}"
    return s.form


def _set_lines(root: etree._Element, ds: etree._Element) -> list[str]:
    """Write the sets of a datasource, each with its members sorted by value.

    Returns:
        One line per set, by name, then one indented line per member.
    """
    sets = _read_sets(ds)
    labels = _labels(sets, lambda s: s.caption, lambda s: s.internal)
    lines: list[str] = []
    for s in _sorted_by_name(sets, lambda s: s.caption, lambda s: s.internal):
        lines.append(f"- {labels[id(s)]}: {_set_text(root, ds, s)}")
        lines += [f"  - {m}" for m in sorted(s.members or [])]
    return lines


def _custom_sql_lines(ds: etree._Element) -> list[str]:
    """Write the Custom SQL queries in full, and whether a connection has Initial SQL.

    The text of an Initial SQL may hold passwords and is never written.

    Returns:
        A ``####`` heading and a code block per query, by name; then one line per
        Initial SQL.
    """
    queries, initial = _read_custom_sql(ds)
    lines: list[str] = []
    for query in sorted(queries, key=lambda q: (q.name, q.label, q.sql)):
        label = f" ({query.label})" if query.label else ""
        lines += [f"#### {query.name}{label}", "```sql", query.sql, "```"]
    for sql in sorted(initial, key=lambda i: i.label):
        label = f" ({sql.label})" if sql.label else ""
        lines.append(f"- Initial SQL{label}: set, text not shown")
    return lines


def _datasource_section(
    root: etree._Element, ds: etree._Element, instances: Instances
) -> list[str]:
    """Write one datasource: connections, extract, fields, calculations, sets, filters, SQL.

    Returns:
        The lines of the datasource, starting with a blank line and its heading.
    """
    info = _read_datasource(ds)
    label = _datasource_names(root).get(info.name, info.caption or info.name)
    lines = ["", f"## Datasource {label}"]
    lines += [f"- connection: {_connection_text(c)}" for c in info.connections]
    if info.extract is not None:
        lines.append(f"- extract: {'on' if info.extract else 'off'}")
    fields = _sorted_by_name(
        _read_fields(ds), lambda f: f.caption, lambda f: f.internal
    )
    lines += _section("### Fields", [_field_line(f) for f in fields])
    calcs = _sorted_by_name(
        _read_calcs(root, ds), lambda c: c.label, lambda c: c.internal
    )
    calc_lines = [line for calc in calcs for line in _calc_lines(root, ds, calc)]
    lines += _section("### Calculated fields", calc_lines)
    lines += _section("### Sets", _set_lines(root, ds))
    lines += _section("### Filters", _datasource_filter_lines(root, ds, instances))
    lines += _section("### Custom SQL", _custom_sql_lines(ds))
    return lines


def _parameter_lines(param: ParameterInfo, label: str) -> list[str]:
    """Write one parameter: type, value, range or list, and the list values in file order.

    Returns:
        The parameter's line, then one indented line per list value.
    """
    parts = [param.datatype]
    if param.value is not None:
        parts.append(f"value {param.value}")
    if param.range_min or param.range_max:
        parts.append(f"range {param.range_min} to {param.range_max}")
    if param.step:
        parts.append(f"step {param.step}")
    if param.domain == "list" or param.values:
        parts.append("list")
    return [
        f"- {label}: {', '.join(parts)}",
        *(f"  - {_unquoted(v)}" for v in param.values),
    ]


def _parameters_section(root: etree._Element) -> list[str]:
    """Write the workbook's parameters, by name.

    Returns:
        The blank line, the heading and the parameter lines; [] without parameters.
    """
    params = [
        p
        for ds in root.findall("./datasources/datasource")
        if ds.get("name") == _PARAMETERS
        for p in _read_parameters(ds)
    ]
    labels = _labels(params, lambda p: p.caption, lambda p: p.internal)
    lines = [
        line
        for p in _sorted_by_name(params, lambda p: p.caption, lambda p: p.internal)
        for line in _parameter_lines(p, labels[id(p)])
    ]
    return _section("## Parameters", lines)


def _name(elem: etree._Element) -> str:
    """Return the name of a sheet or dashboard.

    Returns:
        Its ``name`` attribute, "" without one.
    """
    return elem.get("name", "")


def _describe_markdown(root: etree._Element, title: str) -> str:
    """Describe the workbook as Markdown.

    Args:
        root: The workbook element.
        title: The heading of the description, the file name.

    Returns:
        The lines joined by newlines, ending in one newline.
    """
    build = (root.get("source-build") or "").partition(" ")[0]
    fmt = root.get("version") or "unknown"
    saved = (
        f"Saved by Tableau {build}, file format {fmt}"
        if build
        else f"File format {fmt}"
    )
    lines = [f"# {title}", "", saved]
    names = _datasource_names(root)
    own = [
        ds
        for ds in root.findall("./datasources/datasource")
        if ds.get("name") != _PARAMETERS
    ]
    instances = _instance_columns(root)
    for ds in _sorted_by_name(
        own, lambda d: names.get(d.get("name", ""), ""), lambda d: d.get("name", "")
    ):
        lines += _datasource_section(root, ds, instances)
    lines += _parameters_section(root)
    # Direct children only: a story holds nested copies of sheets and dashboards.
    labels = names if len(own) > 1 else {}
    for ws in _sorted_by_name(root.findall("./worksheets/worksheet"), _name, _name):
        lines += _worksheet_section(root, ws, instances, labels)
    for db in _sorted_by_name(root.findall("./dashboards/dashboard"), _name, _name):
        lines += _dashboard_section(root, db, instances)
    lines += _actions_section(root, instances)
    return "\n".join(lines) + "\n"
