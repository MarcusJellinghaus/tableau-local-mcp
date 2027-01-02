"""The Markdown of the command ``describe``: the full description of a workbook.

One item per line and never cut, in a stable order (file order where the order is
part of the design, else by name), so that a diff of two descriptions shows only
real changes.
"""

from collections import Counter
from collections.abc import Callable

from lxml import etree

from tableau_local_mcp.data_source_info import _read_datasource
from tableau_local_mcp.describe.data_sources import (
    _PARAMETERS,
    CalcInfo,
    FieldInfo,
    ParameterInfo,
    SetInfo,
    _calc_columns,
    _connection_text,
    _datasource_names,
    _read_calcs,
    _read_custom_sql,
    _read_fields,
    _read_head,
    _read_parameters,
    _read_sets,
)
from tableau_local_mcp.describe.field_parts import (
    FieldParts,
    _field_parts,
    _group_members,
    _hierarchies_with_folders,
    _parameter_aliases,
)
from tableau_local_mcp.describe.markdown_sheets import (
    Instances,
    T,
    _actions_section,
    _dashboard_section,
    _datasource_filter_lines,
    _readable_text,
    _sorted_by_name,
    _unquoted,
    _worksheet_section,
)
from tableau_local_mcp.field_reading import _instance_columns
from tableau_local_mcp.formula_fields import _shown_formula
from tableau_local_mcp.formula_text import _unbracket


def _lf(text: str) -> str:
    """Give a stored multi-line text LF line breaks.

    Tableau stores line breaks in formulas and SQL as ``&#13;&#10;``, which the
    parser keeps as CR LF; the description is written with LF only.

    Returns:
        The text with each CR LF and each lone CR as LF.
    """
    return text.replace("\r\n", "\n").replace("\r", "\n")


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


def _field_lines(
    field: FieldInfo, parts: FieldParts | None, description: str
) -> list[str]:
    """Write one field with its role, type, number format, hidden flag and folder.

    Args:
        field: The field.
        parts: Its hidden flag, aliases and folder; None for none.
        description: Its description as it is shown, "" for none.

    Returns:
        ``- <label>: [calculated ]<role>, <type>[, format "<format>"][, hidden]
        [, folder <folder>]``, then the description and one line per alias.
    """
    role = f"calculated {field.role}" if field.calculated else field.role
    items = [role, field.datatype]
    if field.number_format:
        items.append(f'format "{field.number_format}"')
    if parts is not None and parts.hidden:
        items.append("hidden")
    if parts is not None and parts.folder:
        items.append(f"folder {parts.folder}")
    lines = [f"- {field.label}: {', '.join(items)}"]
    if description:
        lines.append(f'  - description: "{description}"')
    if parts is not None:
        lines += [f"  - alias {value} → {alias}" for value, alias in parts.aliases]
    return lines


def _fields_lines(
    root: etree._Element, ds: etree._Element, instances: Instances
) -> list[str]:
    """Write the fields of a datasource by name, then its hierarchies.

    Returns:
        The lines of each field, then one line per hierarchy, by name.
    """
    fields = _read_fields(ds)
    parts = _field_parts(ds, fields)
    lines: list[str] = []
    for field in _sorted_by_name(fields, lambda f: f.caption, lambda f: f.internal):
        part = parts.get(field.key)
        description = _readable_text(root, part.description, instances) if part else ""
        lines += _field_lines(field, part, description)
    labels = {f.key: f.label for f in fields}
    for name, members, folder in _hierarchies_with_folders(ds):
        shown = ", ".join(labels.get(_unbracket(m), _unbracket(m)) for m in members)
        in_folder = f", folder {folder}" if folder else ""
        lines.append(f"- {name}: hierarchy of {shown}{in_folder}")
    return lines


def _calc_lines(
    root: etree._Element,
    ds: etree._Element,
    calc: CalcInfo,
    groups: list[tuple[str, list[str]]],
) -> list[str]:
    """Write one calculated field, bin or group under its own heading.

    Returns:
        The ``####`` heading, the type line and, for a calculated field, the formula
        as a code block; for a group one line per group with its members below.
    """
    parts = [calc.datatype]
    if calc.kind != "calculated":
        parts.append(f"{calc.kind} of {calc.source}")
    if calc.bin_size:
        parts.append(_shown_formula(root, ds, calc.bin_size))
    lines = [f"#### {calc.label}", f"- {', '.join(parts)}"]
    if calc.kind == "calculated":
        lines += ["```", _lf(calc.formula), "```"]
    for group, members in groups:
        lines += [f"- {group}", *(f"  - {m}" for m in members)]
    return lines


def _set_text(root: etree._Element, ds: etree._Element, s: SetInfo) -> str:
    """Say what a set is made of; references by caption.

    Returns:
        ``manual, field <field>`` (``manual`` without members),
        ``top N of <field> by <ranking>``, ``bin of <field>, size <size>``
        or the set's function.
    """
    if s.members is not None:
        text = "manual"
        if s.field:
            text += f", field {_unbracket(_shown_formula(root, ds, s.field))}"
        return f"{text}, also holds ranges" if s.mixed else text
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
        lines += [f"#### {query.name}{label}", "```sql", _lf(query.sql), "```"]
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
    lines += _section("### Fields", _fields_lines(root, ds, instances))
    # _read_calcs reads the columns of _calc_columns in the same order
    calcs = _sorted_by_name(
        zip(_read_calcs(root, ds), _calc_columns(ds), strict=True),
        lambda pair: pair[0].label,
        lambda pair: pair[0].internal,
    )
    calc_lines = [
        line
        for calc, col in calcs
        for line in _calc_lines(root, ds, calc, _group_members(col))
    ]
    lines += _section("### Calculated fields", calc_lines)
    lines += _section("### Sets", _set_lines(root, ds))
    lines += _section("### Filters", _datasource_filter_lines(root, ds, instances))
    lines += _section("### Custom SQL", _custom_sql_lines(ds))
    return lines


def _parameter_lines(
    parameter: ParameterInfo, label: str, aliases: list[tuple[str, str]]
) -> list[str]:
    """Write one parameter: type, value, range or list, and the list values in file order.

    Returns:
        The parameter's line, then one indented line per list value, then one per
        value alias, sorted by value.
    """
    parts = [parameter.datatype]
    if parameter.value is not None:
        parts.append(f"value {parameter.value}")
    if parameter.range_min or parameter.range_max:
        parts.append(f"range {parameter.range_min} to {parameter.range_max}")
    if parameter.step:
        parts.append(f"step {parameter.step}")
    if parameter.domain == "list" or parameter.values:
        parts.append("list")
    return [
        f"- {label}: {', '.join(parts)}",
        *(f"  - {_unquoted(v)}" for v in parameter.values),
        *(f"  - alias {value} → {alias}" for value, alias in aliases),
    ]


def _parameters_section(root: etree._Element) -> list[str]:
    """Write the workbook's parameters, by name.

    Returns:
        The blank line, the heading and the parameter lines; [] without parameters.
    """
    parameters: list[ParameterInfo] = []
    aliases: dict[int, list[tuple[str, str]]] = {}
    for ds in root.findall("./datasources/datasource"):
        if ds.get("name") != _PARAMETERS:
            continue
        # _read_parameters reads the same columns in the same order
        for col, parameter in zip(
            ds.findall("column"), _read_parameters(ds), strict=True
        ):
            parameters.append(parameter)
            aliases[id(parameter)] = _parameter_aliases(col)
    labels = _labels(parameters, lambda p: p.caption, lambda p: p.internal)
    lines = [
        line
        for p in _sorted_by_name(parameters, lambda p: p.caption, lambda p: p.internal)
        for line in _parameter_lines(p, labels[id(p)], aliases[id(p)])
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
    head = _read_head(root)
    saved = (
        f"Saved by Tableau {head.build}, file format {head.file_format}"
        if head.build
        else f"File format {head.file_format}"
    )
    lines = [f"# {title}", "", saved]
    names = _datasource_names(root)
    own = head.datasources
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
