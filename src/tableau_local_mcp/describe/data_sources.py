"""Readers of a datasource's fields, calculated fields, parameters, sets and custom SQL.

They return data for the tools and the command; the callers write the text.
"""

from collections import Counter
from dataclasses import dataclass

from lxml import etree

from tableau_local_mcp.data_source_info import (
    ConnectionInfo,
    _connection_label,
    _real_connections,
)
from tableau_local_mcp.field_columns import _datasource_fields, _field_labels
from tableau_local_mcp.field_lookup import _USER, _sets
from tableau_local_mcp.formula_fields import _shown_formula
from tableau_local_mcp.formula_text import _unbracket
from tableau_local_mcp.set_xml import _member_elems, _member_value, _set_form
from tableau_local_mcp.xml_helpers import _ds_label

# The datasource that holds the workbook's parameters, not a datasource of data
_PARAMETERS = "Parameters"


@dataclass(frozen=True)
class WorkbookHead:
    """What saved a workbook, and its datasources of data."""

    # The Tableau build that saved the file, "" when the file doesn't name one
    build: str
    # The file format version, "unknown" when missing
    file_format: str
    # The top-level datasources but Parameters, in file order
    datasources: list[etree._Element]


def _read_head(root: etree._Element) -> WorkbookHead:
    """Read the Tableau build and file format of a workbook, and its datasources.

    Only top-level datasources count: worksheets repeat each datasource they use as
    a reference.

    Returns:
        The build, the file format and the datasources but Parameters.
    """
    return WorkbookHead(
        build=(root.get("source-build") or "").partition(" ")[0],
        file_format=root.get("version") or "unknown",
        datasources=[
            ds
            for ds in root.findall("./datasources/datasource")
            if ds.get("name") != _PARAMETERS
        ],
    )


def _connection_text(conn: ConnectionInfo) -> str:
    """Return where one connection reads its data from, in a few words.

    Returns:
        The text for the connection's kind; empty values are left out.
    """
    if conn.kind == "published":
        name = conn.friendly_name or conn.dbname
        parts = [
            f"published datasource {name}".rstrip(),
            conn.server,
            f"site {conn.site}" if conn.site else "",
        ]
        return ", ".join(p for p in parts if p)
    if conn.kind == "file":
        return f"{conn.cls} {conn.filename}"
    if conn.kind == "database":
        server = (
            f"{conn.server}:{conn.port}" if conn.server and conn.port else conn.server
        )
        return " ".join(p for p in (conn.cls, server, conn.dbname) if p)
    return conn.cls


def _datasource_names(root: etree._Element) -> dict[str, str]:
    """Name each top-level datasource as the user sees it.

    Returns:
        Internal name -> caption; a caption that several datasources share gets
        the internal name added, ``caption (internal name)``.
    """
    labels = {
        ds.get("name", ""): _ds_label(ds)
        for ds in root.findall("./datasources/datasource")
    }
    counts = Counter(labels.values())
    return {
        name: f"{label} ({name})" if counts[label] > 1 else label
        for name, label in labels.items()
    }


@dataclass(frozen=True)
class FieldInfo:
    """One field of a datasource as the user sees it."""

    # Unbracketed internal name, the key of _datasource_fields
    key: str
    # Stored name, e.g. "[Amount]"
    internal: str
    # Caption, else key
    caption: str
    # Caption, "caption [key]" when several fields share it
    label: str
    # "?" when missing
    role: str
    # "?" when missing
    datatype: str
    # A formula, bin or group
    calculated: bool
    # "" when none
    number_format: str


@dataclass(frozen=True)
class CalcInfo:
    """One calculated field, bin or group of a datasource."""

    label: str
    internal: str
    datatype: str
    # "calculated", "bin" or "group"
    kind: str
    # The field of a bin or group, by caption where it leads back; "" otherwise
    source: str
    # The formula by caption; "" for bins and groups
    formula: str
    # "size S", "size parameter P" or ""
    bin_size: str


def _format_of(col: etree._Element) -> str:
    """Return the number format of a field.

    Tableau writes the default-format attribute with a leading '*'; older workbooks may
    hold <format> children instead.

    Returns:
        The format without the leading '*', or "" when the field has none.
    """
    fmt = col.get("default-format")
    if fmt:
        return fmt.removeprefix("*")
    format_elem = col.find(".//format[@attr='numbers']")
    if format_elem is None:
        format_elem = col.find(".//format[@attr='format-string']")
    return "" if format_elem is None else format_elem.get("value", "")


def _is_calculated(col: etree._Element) -> bool:
    """Tell whether a field has a calculation (a formula, a bin or a group).

    Returns:
        True for a calculated field.
    """
    return col.get("calculation") is not None or col.find("calculation") is not None


def _read_fields(ds: etree._Element) -> list[FieldInfo]:
    """Read each field of a datasource once, as list_fields lists them.

    A field stored only as a raw connection column has the role and type Tableau
    gives it by default.

    Returns:
        The fields, in datasource order.
    """
    fields = _datasource_fields(ds)
    labels = _field_labels(fields)
    return [
        FieldInfo(
            key=key,
            internal=col.get("name") or f"[{key}]",
            caption=col.get("caption") or key,
            label=labels[key],
            role=col.get("role", "?"),
            datatype=col.get("datatype", "?"),
            calculated=_is_calculated(col),
            number_format=_format_of(col),
        )
        for key, col in fields.items()
    ]


def _field_label(col: etree._Element) -> str:
    """Return the column's caption, or its name without brackets when it has no caption."""
    caption = col.get("caption")
    if caption is not None:
        return caption
    name = col.get("name", "")
    if name.startswith("[") and name.endswith("]"):
        return name[1:-1]
    return name


def _calc_columns(ds: etree._Element) -> list[etree._Element]:
    """Return the datasource's own calculated fields, bins and groups.

    The rule is the one the workbook overview counts by: a direct <column> with a
    calculation element or attribute.

    Returns:
        The columns, in datasource order.
    """
    return [
        col
        for col in ds.findall("column")
        if col.find("calculation") is not None or col.get("calculation") is not None
    ]


def _calc_kind(col: etree._Element) -> str:
    """Tell a bin and a group from a calculated field by the calculation's class.

    Returns:
        ``bin``, ``group`` or ``calculated``.
    """
    calc = col.find("calculation")
    cls = "" if calc is None else calc.get("class", "")
    return {"bin": "bin", "categorical-bin": "group"}.get(cls, "calculated")


def _source_caption(
    root: etree._Element, ds: etree._Element, col: etree._Element
) -> str:
    """Return the field a bin or group is made from, by caption where it leads back.

    A bin names its field in ``formula``, a group in ``column``.

    Returns:
        The field's name without the outer brackets.
    """
    calc = col.find("calculation")
    if calc is None:
        return ""
    attr = "formula" if _calc_kind(col) == "bin" else "column"
    return _unbracket(_shown_formula(root, ds, calc.get(attr, "")))


def _formula_of(col: etree._Element) -> str:
    """Return the stored formula of a calculated field.

    Returns:
        The formula of the calculation element, else the calculation attribute.
    """
    calc = col.find("calculation")
    if calc is not None:
        return calc.get("formula", calc.text or "").strip()
    return col.get("calculation", "").strip()


def _bin_size(col: etree._Element) -> str:
    """Return the size of a bin, fixed or set by a parameter.

    Returns:
        ``size S``, ``size parameter P``, or "" for a bin without size and other fields.
    """
    calc = col.find("calculation")
    if _calc_kind(col) != "bin" or calc is None:
        return ""
    if size := calc.get("size"):
        return f"size {size}"
    if size_parameter := calc.get("size-parameter"):
        return f"size parameter {size_parameter}"
    return ""


def _read_calcs(root: etree._Element, ds: etree._Element) -> list[CalcInfo]:
    """Read the datasource's own calculated fields, bins and groups.

    Labels tell apart fields with equal captions, as list_fields does.
    Formulas and sources show fields by caption where the caption leads back to the
    field, so they work as input again.

    Returns:
        The calculated fields, in datasource order.
    """
    cols = _calc_columns(ds)
    all_labels = _field_labels(_datasource_fields(ds))
    calcs: list[CalcInfo] = []
    for col in cols:
        kind = _calc_kind(col)
        calculated = kind == "calculated"
        calcs.append(
            CalcInfo(
                label=all_labels.get(
                    _unbracket(col.get("name", "")), _field_label(col)
                ),
                internal=col.get("name", ""),
                datatype=col.get("datatype", "?"),
                kind=kind,
                source="" if calculated else _source_caption(root, ds, col),
                formula=(
                    _shown_formula(root, ds, _formula_of(col)) if calculated else ""
                ),
                bin_size=_bin_size(col),
            )
        )
    return calcs


@dataclass(frozen=True)
class ParameterInfo:
    """One parameter of the Parameters datasource."""

    # Caption, else internal name
    caption: str
    internal: str
    datatype: str
    # None when the column has no value attribute
    value: str | None
    # param-domain-type, "" when missing
    domain: str
    # "" when missing
    range_min: str
    range_max: str
    # The range's granularity, "" when missing
    step: str
    # List values in file order
    values: list[str]


@dataclass(frozen=True)
class SetInfo:
    """One set of a datasource and what it is made of."""

    caption: str
    internal: str
    # "manual", "top", "bottom", "bin", the groupfilter function, or "no definition"
    form: str
    # Manual sets only, else None
    members: list[str] | None
    # A manual set that also holds ranges
    mixed: bool
    # Top/bottom N
    count: str
    # Top/bottom and manual: the level, "" for a manual set without members;
    # bin: the expression (stored references)
    field: str
    # Top/bottom: the ranking expression
    by_field: str
    # Bin size
    size: str


@dataclass(frozen=True)
class CustomSql:
    """One Custom SQL query of a datasource."""

    # Relation name, "unnamed" when missing
    name: str
    # Connection label, "" when the datasource has one connection
    label: str
    sql: str


@dataclass(frozen=True)
class InitialSql:
    """The Initial SQL of one connection; its text may hold passwords."""

    label: str
    text: str


def _read_parameters(parameters_ds: etree._Element) -> list[ParameterInfo]:
    """Read the parameters of the Parameters datasource.

    Returns:
        The parameters, in file order.
    """
    parameters: list[ParameterInfo] = []
    for col in parameters_ds.findall("column"):
        range_elem = col.find("range")
        bounds = (
            {} if range_elem is None else {k: str(v) for k, v in range_elem.items()}
        )
        parameters.append(
            ParameterInfo(
                caption=col.get("caption") or col.get("name", "?"),
                internal=col.get("name", "?"),
                datatype=col.get("datatype", "?"),
                value=col.get("value"),
                domain=col.get("param-domain-type", ""),
                range_min=bounds.get("min", ""),
                range_max=bounds.get("max", ""),
                step=bounds.get("granularity", ""),
                values=[m.get("value", "?") for m in col.iterfind("members/member")],
            )
        )
    return parameters


def _set_info(s: etree._Element) -> SetInfo:
    """Read one set: manual with members, top or bottom N, bin, or another function.

    Older workbooks of this server kept a Top N set's field and ranking as
    attributes of the end groupfilter; they are read when the child groupfilters
    are missing.

    Returns:
        The set; "?" for a part the form needs but the file lacks.
    """
    info = {
        "caption": s.get("caption") or s.get("name", "?"),
        "internal": s.get("name", ""),
    }
    form = _set_form(s)
    if form in ("members", "single", "mixed"):
        member_elems = _member_elems(s)
        return SetInfo(
            **info,
            form="manual",
            members=[_member_value(m.get("member", "")) for m in member_elems],
            mixed=form == "mixed",
            count="",
            field=member_elems[0].get("level", "") if member_elems else "",
            by_field="",
            size="",
        )
    gf = s.find("groupfilter")
    func = gf.get("function", "") if gf is not None else ""
    if gf is not None and func == "end":
        levels = gf.find(".//groupfilter[@function='level-members']")
        order = gf.find(".//groupfilter[@function='order']")
        return SetInfo(
            **info,
            form="top" if gf.get("end", "top") == "top" else "bottom",
            members=None,
            mixed=False,
            count=gf.get("count", "?"),
            field=(
                levels.get("level", "?") if levels is not None else gf.get("field", "?")
            ),
            by_field=(
                order.get("expression", "?")
                if order is not None
                else gf.get(_USER + "ui-filter-by-field", "?")
            ),
            size="",
        )
    if gf is not None and func == "bucket":
        size_gf = gf.find("groupfilter")
        return SetInfo(
            **info,
            form="bin",
            members=None,
            mixed=False,
            count="",
            field=gf.get("expression", "?"),
            by_field="",
            size=size_gf.get("expression", "?") if size_gf is not None else "?",
        )
    return SetInfo(
        **info,
        form=func or "no definition",
        members=None,
        mixed=False,
        count="",
        field="",
        by_field="",
        size="",
    )


def _read_sets(ds: etree._Element) -> list[SetInfo]:
    """Read the sets of a datasource.

    Returns:
        The sets, in file order.
    """
    return [_set_info(s) for s in _sets(ds)]


def _read_custom_sql(
    ds: etree._Element,
) -> tuple[list[CustomSql], list[InitialSql]]:
    """Read a datasource's Custom SQL queries and the Initial SQL of its connections.

    Each query is read once per (connection, name, stripped text), even when
    <object-graph> repeats it. Queries are labelled by their connection only when
    the datasource has several connections. A connection's two Initial SQL
    attributes are joined by a newline, an equal second one dropped.

    Returns:
        The queries and the Initial SQL, each in file order.
    """
    labels = {
        nc.get("name", ""): _connection_label(nc)
        for nc in ds.findall("connection/named-connections/named-connection")
    }
    conns = _real_connections(ds)
    keys = dict.fromkeys(
        (
            rel.get("connection", ""),
            rel.get("name") or "unnamed",
            (rel.text or "").strip(),
        )
        for rel in ds.iter("relation")
        if rel.get("type") == "text" and (rel.text or "").strip()
    )
    queries = [
        CustomSql(
            name=name,
            label=labels.get(connection, connection) if len(conns) > 1 else "",
            sql=sql,
        )
        for connection, name, sql in keys
    ]
    initial: list[InitialSql] = []
    for conn in conns:
        parent = conn.getparent()
        label = (
            labels.get(parent.get("name", ""), "")
            if parent is not None and parent.tag == "named-connection"
            else ""
        )
        values = (
            conn.get(attr, "").strip() for attr in ("one-time-sql", "initial-sql")
        )
        text = "\n".join(dict.fromkeys(v for v in values if v))
        if text:
            initial.append(InitialSql(label=label, text=text))
    return queries, initial
