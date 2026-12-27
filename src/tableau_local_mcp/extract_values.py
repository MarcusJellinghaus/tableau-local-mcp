"""The values of a field, read from its column in the workbook's extract.

A field is found through the metadata records of the extract's own hyper connection: the
records' ``local-name`` is the field, ``remote-name`` the extract column and ``parent-name``
the ``<relation>`` whose ``table`` attribute names the extract table. The federated
connection's records describe the original source and are not read.
"""

from dataclasses import dataclass

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from tableauhyperapi import TableName

from tableau_local_mcp.formula_fields import _PARAMETERS, _Field, _known_fields
from tableau_local_mcp.formula_text import _split_chain, _unbracket

# (table, extract column) of a field; table None when no relation names it.
_Column = tuple[TableName | None, str]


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


def _hyper_connections(ds: etree._Element, entry: str) -> list[etree._Element]:
    """Return the hyper connections of ``ds`` that read the extract ``entry``.

    Returns:
        The ``<extract>`` connections, then the top-level ones, whose ``dbname`` with
        backslashes as ``/`` is ``entry``.
    """
    conns = ds.findall("extract/connection[@class='hyper']") + ds.findall(
        "connection[@class='hyper']"
    )
    return [c for c in conns if c.get("dbname", "").replace("\\", "/") == entry]


def _extract_columns(ds: etree._Element, entry: str) -> dict[str, _Column]:
    """Map each internal name to its table and extract column.

    Read from the column metadata records of the datasource's hyper connections for
    ``entry``. A record's table comes from the relation of that connection, at any depth,
    whose ``name`` is the record's unbracketed ``parent-name``; without one the table is
    None, so that one record doesn't hide the other fields.

    Returns:
        Internal name (bracketed) -> (table, extract column); the first record of a name
        wins.
    """
    columns: dict[str, _Column] = {}
    for conn in _hyper_connections(ds, entry):
        tables: dict[str, TableName | None] = {}
        for rel in conn.iter("relation"):
            name = rel.get("name")
            if name is not None and name not in tables:
                tables[name] = _table_name(rel.get("table", ""))
        for record in conn.findall("metadata-records/metadata-record[@class='column']"):
            local = (record.findtext("local-name") or "").strip()
            remote = record.findtext("remote-name") or ""
            if not local or not remote or local in columns:
                continue
            parent = _unbracket((record.findtext("parent-name") or "").strip())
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
            calculated field, bin, group or set, unknown, names several columns, or its
            table is not named in the extract.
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
    hits: list[tuple[etree._Element, _Field, _Column | None]] = []
    for ds, columns in mapped.items():
        if not columns and ds.get("name") != _PARAMETERS:
            continue
        for f in _known_fields(ds):
            col = columns.get(f.name)
            named = field in (f.caption, f.name, _unbracket(f.name))
            if not named and (col is None or col[1] != field):
                continue
            if (
                table_name is None
                or col is None
                or col[0] is None
                or col[0].name.unescaped == table_name
            ):
                hits.append((ds, f, col))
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
