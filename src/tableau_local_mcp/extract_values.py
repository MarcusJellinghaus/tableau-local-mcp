"""The values of a field, read from its column in the workbook's extract.

A field is found through the metadata records of the extract's own hyper connection: the
records' ``local-name`` is the field, ``remote-name`` the extract column and ``parent-name``
the ``<relation>`` whose ``table`` attribute names the extract table. The federated
connection's records describe the original source and are not read.

A column's values come in one of two kinds: a list (text and yes/no columns), at most
``PAGE_SIZE`` values per page, most rows first; or a range (number, date and time
columns), the smallest and the largest value.
"""

from dataclasses import dataclass

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from tableauhyperapi import (
    Connection,
    Name,
    SqlType,
    TableName,
    TypeTag,
    escape_string_literal,
)

from tableau_local_mcp.formula_fields import _PARAMETERS, _Field, _known_fields
from tableau_local_mcp.formula_text import _split_chain, _unbracket

PAGE_SIZE = 20  # values per page
VALUE_CHARS = 100  # longest value before it is cut

# (table, extract column) of a field; table None when no relation names it.
_Column = tuple[TableName | None, str]
# A field that `field` names: its datasource, the field, its column (None if not stored).
_Hit = tuple[etree._Element, _Field, _Column | None]

_TEXT_TAGS = frozenset({TypeTag.TEXT, TypeTag.VARCHAR, TypeTag.CHAR})
_RANGE_TAGS = frozenset(
    {
        TypeTag.SMALL_INT,
        TypeTag.INT,
        TypeTag.BIG_INT,
        TypeTag.NUMERIC,
        TypeTag.FLOAT,
        TypeTag.DOUBLE,
        TypeTag.DATE,
        TypeTag.TIME,
        TypeTag.TIMESTAMP,
        TypeTag.TIMESTAMP_TZ,
    }
)
_NULL_NOTE = "some rows have no value (NULL)"
_CUT_NOTE = f"values longer than {VALUE_CHARS} characters are cut, marked with …"


@dataclass(frozen=True)
class ExtractColumn:
    """A field's column in the extract."""

    label: str  # the field's caption, shown in the reply
    table: TableName  # e.g. TableName("Extract", "Extract")
    column: str  # the extract column, e.g. "Region"


def _table_name(table: str) -> TableName | None:
    """Read a relation's ``table`` attribute as a Hyper table name.

    Returns:
        ``[a].[b]`` as ``TableName("a", "b")``, ``[a]`` as ``TableName("a")``; None for
        an empty attribute or more than three names.
    """
    parts: list[str] = []
    rest: str | None = table
    while rest is not None:
        split = _split_chain(rest)
        if split is None:
            parts.append(_unbracket(rest))
            rest = None
        else:
            parts.append(_unbracket(split[0]))
            rest = split[1]
    if not all(parts) or len(parts) > 3:
        return None
    return TableName(*parts)


def _reads(conn: etree._Element, entry: str) -> bool:
    """Tell whether a connection's ``dbname``, backslashes as ``/``, is ``entry``.

    Returns:
        True when the connection reads the extract ``entry``.
    """
    return conn.get("dbname", "").replace("\\", "/") == entry


def _hyper_connections(
    ds: etree._Element, entry: str
) -> list[tuple[etree._Element, str | None]]:
    """Return the connections of ``ds`` whose records describe the extract ``entry``.

    An ``<extract>`` or top-level hyper connection holds its own relations and records.
    A live connection to a packaged .hyper is a named connection of the federated
    connection, which holds the relations and records of all its named connections;
    there only the relations whose ``connection`` is that named connection count.

    Returns:
        (connection holding the records, named connection to keep or None for all):
        the ``<extract>`` connections, the top-level ones, then the federated ones.
    """
    found: list[tuple[etree._Element, str | None]] = [
        (c, None)
        for c in ds.findall("extract/connection[@class='hyper']")
        + ds.findall("connection[@class='hyper']")
        if _reads(c, entry)
    ]
    for fed in ds.findall("connection[@class='federated']"):
        for named in fed.findall("named-connections/named-connection"):
            hyper = named.find("connection[@class='hyper']")
            if hyper is not None and _reads(hyper, entry):
                found.append((fed, named.get("name", "")))
    return found


def _extract_columns(ds: etree._Element, entry: str) -> dict[str, _Column]:
    """Map each internal name to its table and extract column.

    Read from the column metadata records of the datasource's connections for ``entry``
    (see ``_hyper_connections``). A record's table comes from the relation of that
    connection, at any depth, whose ``name`` is the record's unbracketed
    ``parent-name``; without one the table is None, so that one record doesn't hide the
    other fields. In a federated connection, a record whose relation belongs to another
    named connection is skipped.

    Returns:
        Internal name (bracketed) -> (table, extract column); the first record of a name
        wins.
    """
    columns: dict[str, _Column] = {}
    for conn, via in _hyper_connections(ds, entry):
        tables: dict[str, TableName | None] = {}
        for rel in conn.iter("relation"):
            name = rel.get("name")
            if via is not None and rel.get("connection") != via:
                continue
            if name is not None and name not in tables:
                tables[name] = _table_name(rel.get("table", ""))
        for record in conn.findall("metadata-records/metadata-record[@class='column']"):
            local = (record.findtext("local-name") or "").strip()
            remote = record.findtext("remote-name") or ""
            if not local or not remote or local in columns:
                continue
            parent = _unbracket((record.findtext("parent-name") or "").strip())
            if via is not None and parent not in tables:
                continue
            columns[local] = (tables.get(parent), remote)
    return columns


def _same_name_message(field: str, found: list[_Column]) -> str:
    """Describe a field text that names several extract columns.

    Returns:
        The refusal, listing each column as ``field`` accepts it; a column in several
        tables with those tables, and the hint to pass ``table_name``.
    """
    columns = sorted({column for _, column in found})
    shown: list[str] = []
    for column in columns:
        tables = sorted(
            {t.name.unescaped for t, c in found if c == column and t is not None}
        )
        if len(tables) > 1:
            shown.append(f"{column} (tables {', '.join(tables)})")
        else:
            shown.append(column)
    message = (
        f"'{field}' names several columns of the extract; pass one of them as field: "
        + ", ".join(shown)
    )
    if any(" (tables " in s for s in shown):
        message += "; for those, pass table_name too"
    return message


def _derived(f: _Field) -> bool:
    """Tell whether a field is made in the workbook rather than read from a table.

    Calculated fields, bins and groups are columns with a ``<calculation>``; sets are
    ``<group>`` elements. A field without either, read from another connection than the
    extract, is not derived.

    Returns:
        True for a derived field.
    """
    return f.elem.tag == "group" or (
        f.elem.tag == "column" and f.elem.find("calculation") is not None
    )


def _in_table(hits: list[_Hit], field: str, table_name: str) -> list[_Hit]:
    """Keep the hits whose column is in table ``table_name``, and those without a table.

    Returns:
        The kept hits.

    Raises:
        ToolFailure: Only other tables hold a column of ``field``; the message names
            them.
    """
    kept = [
        hit
        for hit in hits
        if hit[2] is None or hit[2][0] is None or hit[2][0].name.unescaped == table_name
    ]
    if any(hit[2] is not None for hit in kept):
        return kept
    others = sorted(
        {
            hit[2][0].name.unescaped
            for hit in hits
            if hit[2] is not None and hit[2][0] is not None
        }
    )
    if others:
        raise ToolFailure(
            f"'{field}' is not in table '{table_name}' of the extract; tables with it: "
            f"{', '.join(others)}."
        )
    return kept


def _extract_column(
    root: etree._Element, entry: str, field: str, table_name: str | None
) -> ExtractColumn:
    """Find the extract column a field names.

    Only the datasources whose hyper connection reads ``entry`` are searched, plus
    Parameters for its refusal. ``field`` is a caption, an internal name (with or without
    brackets) or an extract column; ``table_name`` narrows the hits to one table by its
    unescaped name.

    Returns:
        The field's label, table and extract column.

    Raises:
        ToolFailure: No datasource uses the extract, the field is a parameter, a
            calculated field, bin, group or set, unknown, names several columns, is only
            in tables other than ``table_name``, or its table is not named in the extract.
    """
    mapped = {
        ds: _extract_columns(ds, entry)
        for ds in root.findall("./datasources/datasource")
    }
    if not any(mapped.values()):
        raise ToolFailure(
            f"No datasource of the workbook uses extract '{entry}'; its fields can't be "
            "found."
        )
    hits: list[_Hit] = []
    for ds, columns in mapped.items():
        if not columns and ds.get("name") != _PARAMETERS:
            continue
        for f in _known_fields(ds):
            col = columns.get(f.name)
            named = field in (f.caption, f.name, _unbracket(f.name))
            stored = col is not None and (named or col[1] == field)
            if stored or (named and (ds.get("name") == _PARAMETERS or _derived(f))):
                hits.append((ds, f, col))
    if table_name is not None:
        hits = _in_table(hits, field, table_name)
    found: list[_Column] = []
    for _, _, col in hits:
        if col is not None and col not in found:
            found.append(col)
    if len(found) == 1:
        table, column = found[0]
        if table is None:
            raise ToolFailure(
                f"'{field}': the extract doesn't say which table holds its column "
                f"'{column}'."
            )
        label = next(f.caption for _, f, col in hits if col == found[0])
        return ExtractColumn(label, table, column)
    if found:
        raise ToolFailure(_same_name_message(field, found))
    if any(ds.get("name") == _PARAMETERS for ds, _, _ in hits):
        raise ToolFailure(
            f"'{field}' is a parameter, not a field of the extract. See "
            "tableau_list_parameters."
        )
    if hits:
        raise ToolFailure(
            f"'{field}' is a calculated field, bin, group or set: its values aren't "
            "stored in the extract. See tableau_list_calculated_fields."
        )
    captions: list[str] = []
    for ds, columns in mapped.items():
        for f in _known_fields(ds):
            if f.name in columns and f.caption not in captions:
                captions.append(f.caption)
    raise ToolFailure(
        f"No field '{field}' in extract '{entry}'. Available: {', '.join(captions)}"
    )


def _kind(sql_type: SqlType) -> str:
    """Pick how a column's values are shown.

    Returns:
        ``"list"`` for text and yes/no columns, ``"range"`` for number, date and time
        columns.

    Raises:
        ToolFailure: Any other type (bytes, JSON, interval, spatial), named in the message.
    """
    if sql_type.tag in _TEXT_TAGS or sql_type.tag == TypeTag.BOOL:
        return "list"
    if sql_type.tag in _RANGE_TAGS:
        return "range"
    raise ToolFailure(
        f"The values of a {sql_type} column can't be shown; only text, yes/no, number, "
        "date and time columns are supported."
    )


def _value_text(value: object) -> tuple[str, bool]:
    r"""Write one value as a line that can be copied into a filter.

    Empty text is ``""``; yes/no values are ``true`` and ``false``; text longer than
    ``VALUE_CHARS`` is cut and marked with ``…``; ``\r`` and ``\n`` are written as
    backslash escapes so the value stays on one line. ``|`` is left as it is. Numbers,
    dates and times are written with ``str()``: no separators, no rounding.

    Returns:
        The line, and whether the value was cut.
    """
    if isinstance(value, bool):
        return ("true" if value else "false"), False
    if isinstance(value, str):
        if not value:
            return '""', False
        cut = len(value) > VALUE_CHARS
        text = value[:VALUE_CHARS].replace("\r", "\\r").replace("\n", "\\n")
        return (text + "…" if cut else text), cut
    return str(value), False


def _counted(count: int, noun: str) -> str:
    """Write a count with its noun, plural unless the count is 1.

    Returns:
        E.g. ``1 page``, ``2 pages``, ``3 matches``.
    """
    if count == 1:
        return f"{count} {noun}"
    return f"{count} {noun}{'es' if noun.endswith('ch') else 's'}"


def _range_reply(conn: Connection, label: str, table: TableName, column: Name) -> str:
    """The reply for a number, date or time column: its smallest and largest value.

    NaN is the largest number, as Hyper's ``MAX`` sorts it.

    Returns:
        The heading line, and the NULL note when the column has NULLs.
    """
    smallest, largest, different, nulls = conn.execute_list_query(
        f"SELECT MIN({column}), MAX({column}), COUNT(DISTINCT {column}), "  # noqa: S608  # Name and TableName escape the names
        f"COUNT(*) - COUNT({column}) FROM {table}"
    )[0]
    if different == 0:
        lines = [f"{label}: no values"]
    else:
        lines = [
            f"{label}: {_value_text(smallest)[0]} to {_value_text(largest)[0]}, "
            + _counted(different, "different value")
        ]
    if nulls:
        lines.append(_NULL_NOTE)
    return "\n".join(lines)


def _list_reply(
    conn: Connection,
    label: str,
    table: TableName,
    column: Name,
    text: bool,
    page: int,
    search: str | None,
) -> str:
    """The reply for a text or yes/no column: one page of its values, most rows first.

    Values are grouped by the column, so a case-insensitive collation gives one line per
    value; text is shown as its binary-smallest spelling, the same in every call. Hyper
    writes any expression of a grouped column as the group's first row, so the spellings
    are grouped first (``"b"``, binary) and those groups then by the column's own
    collation (``"g"``). Ties are sorted by the shown value, so pages neither repeat nor
    skip values. With ``search``, only values containing it, ignoring case, count, and a
    value equal to it comes first. ``POSITION`` takes the search text as plain
    characters.

    Returns:
        The heading line, one value per line, and the closing notes.
    """
    c = column
    cond = "TRUE"
    exact = ""
    if search is not None:
        lit = escape_string_literal(search)
        cond = f"POSITION(LOWER({lit}) IN LOWER({c})) > 0"
        exact = f'MAX(CASE WHEN LOWER("b") = LOWER({lit}) THEN 1 ELSE 0 END) DESC, '
    total, nulls = conn.execute_list_query(
        f"SELECT COUNT(DISTINCT CASE WHEN {cond} THEN {c} END), "  # noqa: S608  # names escaped, search through escape_string_literal
        f"COUNT(*) - COUNT({c}) FROM {table}"
    )[0]
    key = f'{c} COLLATE "binary"' if text else str(c)
    rows = conn.execute_list_query(
        f'SELECT MIN("b") AS "v" FROM (SELECT {key} AS "b", MIN({c}) AS "g", '  # noqa: S608  # names escaped, search through escape_string_literal
        f'COUNT(*) AS "n" FROM {table} WHERE {c} IS NOT NULL AND {cond} '
        f'GROUP BY {key}) AS "s" GROUP BY "g" ORDER BY {exact}SUM("n") DESC, "v" '
        f"LIMIT {PAGE_SIZE} OFFSET {(page - 1) * PAGE_SIZE}"
    )
    found = f' for "{search}"' if search is not None else ""
    if total == 0:
        heading = (
            f'{label}: no value contains "{search}"'
            if search is not None
            else f"{label}: no values"
        )
    elif not rows:
        what = _counted(total, "match") + found if search else _counted(total, "value")
        pages = -(-total // PAGE_SIZE)
        heading = (
            f"{label}: page {page} is past the end; {what}, {_counted(pages, 'page')}"
        )
    else:
        first = (page - 1) * PAGE_SIZE + 1
        last = first + len(rows) - 1
        noun = "matches" if search is not None else "values"
        heading = f"{label}: {noun} {first}-{last} of {total}{found}, most rows first"
        if last < total:
            heading += f"; next: page {page + 1}"
    texts = [_value_text(row[0]) for row in rows]
    lines = [heading, *(line for line, _ in texts)]
    if nulls and search is None:
        lines.append(_NULL_NOTE)
    if any(cut for _, cut in texts):
        lines.append(_CUT_NOTE)
    return "\n".join(lines)


def _values_reply(
    conn: Connection,
    label: str,
    table: TableName,
    column: str,
    page: int,
    search: str | None,
) -> str:
    """The reply for one field: the heading line, one value per line, closing notes.

    The column type decides the kind (see ``_kind``). The values come from the whole
    table: no filter of the workbook is applied.

    Returns:
        The reply text.

    Raises:
        ToolFailure: The table has no such column, the column type is not supported,
            ``page`` above 1 or ``search`` on a number or date column, or ``search``
            on a yes/no column.
    """
    definition = conn.catalog.get_table_definition(table)
    col = definition.get_column_by_name(column)
    if col is None:
        raise ToolFailure(f"Table {table} has no column '{column}'.")
    kind = _kind(col.type)
    if kind == "range":
        if search is not None:
            raise ToolFailure(
                f"'{label}' is a number or date field: search applies to text fields only."
            )
        if page > 1:
            raise ToolFailure(
                f"'{label}' is a number or date field: its smallest and largest value fit "
                "on one page; page applies to text and yes/no fields only."
            )
        return _range_reply(conn, label, table, Name(column))
    if search is not None and col.type.tag == TypeTag.BOOL:
        raise ToolFailure(
            f"'{label}' is a yes/no field: search applies to text fields only."
        )
    text = col.type.tag in _TEXT_TAGS
    return _list_reply(conn, label, table, Name(column), text, page, search)
