"""MCP tools that list, describe and query Hyper extracts."""

import itertools
import re
import shutil
import tempfile
from typing import Annotated

from mcp.types import ToolAnnotations
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel, ConfigDict, Field, model_validator
from tableauhyperapi import Connection, HyperException, HyperProcess, TableName

from tableau_local_mcp.app import mcp
from tableau_local_mcp.extract_values import _extract_column, _values_reply
from tableau_local_mcp.hyper_engine import (
    _HYPER_TYPES,
    _datasource_labels,
    _extract_label,
    _extract_names,
    _get_hyper_process,
    _hyper_failure,
    _resolve_hyper_path,
    _stamp_of,
    _unpack,
)
from tableau_local_mcp.state import context
from tableau_local_mcp.workbook_io import _check_path, _parse_workbook

# Possessive and atomic groups: Hyper's block comments don't nest and its line comments end
# only at \r or \n, so a backtracking match could skip a statement hidden inside a "comment".
_FIRST_KEYWORD = re.compile(
    r"(?:\s++|--[^\r\n]*+|(?>/\*.*?\*/))*+(?:select|with)\b", re.IGNORECASE | re.DOTALL
)
_EXTERNAL = re.compile(r"\bexternal\b", re.IGNORECASE)
_UNICODE_ESCAPE = re.compile(r"u&[\"']", re.IGNORECASE)

# Longest sample cell of tableau_describe_hyper_table before it is cut
_SAMPLE_CHARS = 40
# Longest cell of tableau_query_hyper before it is cut
_CELL_CHARS = 50

HyperPath = Annotated[
    str,
    Field(
        description="Path to a .hyper or .twbx file, relative to the project folder",
        min_length=1,
    ),
]

# The extract_name field of the describe and query inputs
ExtractName = Annotated[
    str | None,
    Field(
        description=(
            "Exact name of the .hyper inside a .twbx, as tableau_list_hyper_tables shows it. "
            "If omitted, the only extract is used; with several, the reply is an error "
            "listing their names."
        ),
    ),
]


class HyperFileInput(BaseModel):
    """Input for Hyper file operations."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: HyperPath


@mcp.tool(
    name="tableau_list_hyper_tables",
    annotations=ToolAnnotations(
        title="List Tables in a Hyper Extract",
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def tableau_list_hyper_tables(params: HyperFileInput) -> str:
    """List the tables of a .hyper extract file, one line per table.

    Works with both .hyper files directly and .twbx files. Each line reads
    `"Extract"."Extract": 5 columns, 1,000 rows`: the schema and table names as
    a query writes them. For a .twbx with several extracts, a heading line
    `Extract '<entry>' (<datasources>):` comes before each file's tables; the
    entry is the extract_name to pass.

    This is the first tool to call when exploring data in a Tableau extract.
    It shows you which tables are available so you can then use
    tableau_describe_hyper_table.

    Args:
        params (HyperFileInput): Contains filepath to .hyper or .twbx file.

    Returns:
        str: One line per table, then a line naming the tools to call next.
    """
    names = _extract_names(params.filepath)
    # (entry, heading, path); the heading is shown only for several extracts
    files: list[tuple[str | None, str | None, str]]
    if len(names) > 1:
        # One stamp for all entries: a stamp per entry would let a change on disk
        # mid-listing delete the extracts this call has already unpacked.
        path = _check_path(params.filepath, _HYPER_TYPES)
        stamp = _stamp_of(path)
        labels = _datasource_labels(path)
        files = [
            (n, _extract_label(n, labels), _unpack(path, stamp, n, params.filepath))
            for n in names
        ]
    else:
        hyper_path, entry = _resolve_hyper_path(params.filepath)
        files = [(entry, None, hyper_path)]

    lines: list[str] = []
    total_tables = 0
    # The entry and path being read, so a failure names the extract
    current: tuple[str | None, str | None] = (None, None)
    try:
        with _get_hyper_process() as hyper:
            for entry, heading, hyper_path in files:
                current = (entry, hyper_path)
                file_lines, count = _file_table_lines(hyper, hyper_path)
                if heading:
                    lines.append(f"Extract {heading}:")
                    lines += [f"  {line}" for line in file_lines] or ["  no tables"]
                else:
                    lines += file_lines
                total_tables += count
    except HyperException as e:
        read_entry, read_path = current
        failure = _hyper_failure(e, params.filepath, read_entry, read_path or "")
        raise failure from e

    if total_tables == 0:
        return "No tables found in this Hyper file."

    hint = "Columns: tableau_describe_hyper_table"
    if context.allow_sql_queries:
        hint += "; SQL: tableau_query_hyper"
    lines.append(hint)
    return "\n".join(lines)


def _file_table_lines(hyper: HyperProcess, hyper_path: str) -> tuple[list[str], int]:
    """Open one Hyper file and return its `_table_lines`.

    Returns:
        The lines, and the number of tables they list.
    """
    with Connection(endpoint=hyper.endpoint, database=hyper_path) as conn:
        return _table_lines(conn)


def _table_lines(conn: Connection) -> tuple[list[str], int]:
    """One line per table of one Hyper file: `"schema"."table": N columns, M rows`.

    `str(TableName)` gives the quoted `"schema"."table"` form a query uses.

    Returns:
        The lines, one per table.
    """
    catalog = conn.catalog
    lines: list[str] = []
    for schema in catalog.get_schema_names():
        for table in catalog.get_table_names(schema):
            columns = len(catalog.get_table_definition(table).columns)
            rows = conn.execute_scalar_query(
                f"SELECT COUNT(*) FROM {table}"  # noqa: S608  # TableName escapes the name
            )
            lines.append(f"{table}: {columns} columns, {rows:,} rows")
    return lines, len(lines)


class HyperTableInput(BaseModel):
    """Input for describing a specific table in a Hyper file."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: HyperPath
    table_name: str | None = Field(
        default=None,
        description="Table name to describe. If omitted and only one table exists, it is used automatically.",
    )
    schema_name: str | None = Field(
        default="Extract",
        description="Schema name (default: 'Extract', which is Tableau's default schema for extracts).",
    )
    extract_name: ExtractName = None
    field: str | None = Field(
        default=None,
        description=(
            "Show this field's values instead of the columns: caption, internal name or "
            "extract column; for a .hyper the column."
        ),
    )
    page: int = Field(default=1, ge=1, description="Page of 20 values; needs field.")
    search: str | None = Field(
        default=None,
        min_length=1,
        description="Only values containing this text, ignoring case; text fields; needs field.",
    )

    @model_validator(mode="after")
    def _options_need_field(self) -> "HyperTableInput":
        """Refuse page above 1 or search without field.

        Returns:
            The input, unchanged.

        Raises:
            ValueError: page or search is given without field.
        """
        if self.field is None and (self.page > 1 or self.search is not None):
            raise ValueError(
                "page and search need field: name the field whose values to show."
            )
        return self


def _pick_table(conn: Connection, schema: str, table_name: str | None) -> TableName:
    """Choose the table to describe: `table_name`, or the only table of `schema`.

    Returns:
        The table.

    Raises:
        ToolFailure: The schema has no tables, holds several and no `table_name` is
            given, or has no table of that name.
    """
    all_tables = conn.catalog.get_table_names(schema)
    if not all_tables:
        raise ToolFailure(f"No tables found in schema '{schema}'.")
    names = ", ".join(str(t) for t in all_tables)
    if table_name is None:
        if len(all_tables) == 1:
            return all_tables[0]
        raise ToolFailure(
            f"Multiple tables found in schema '{schema}'. "
            f"Please specify table_name. Available: {names}"
        )
    target = TableName(schema, table_name)
    if not conn.catalog.has_table(target):
        raise ToolFailure(
            f"Table '{table_name}' not found in schema '{schema}'. Available: {names}"
        )
    return target


def _field_values(conn: Connection, params: HyperTableInput, entry: str | None) -> str:
    """The reply for `params.field`: its values, from the workbook's extract or the .hyper.

    In a .twbx the workbook names the field's table and column; in a .hyper the field
    is a column of the chosen table.

    Returns:
        The `_values_reply` text.

    Raises:
        ToolFailure: The field can't be found or its values can't be shown.
    """
    field = params.field or ""
    if entry is not None:
        root = _parse_workbook(params.filepath).getroot()
        col = _extract_column(root, entry, field, params.table_name)
        label, table, column = col.label, col.table, col.column
    else:
        table = _pick_table(conn, params.schema_name or "Extract", params.table_name)
        columns = conn.catalog.get_table_definition(table).columns
        if all(c.name.unescaped != field for c in columns):
            available = ", ".join(c.name.unescaped for c in columns)
            raise ToolFailure(
                f"No column '{field}' in table {table}. Available: {available}"
            )
        label, column = field, field
    return _values_reply(conn, label, table, column, params.page, params.search)


@mcp.tool(
    name="tableau_describe_hyper_table",
    annotations=ToolAnnotations(
        title="Describe a Hyper Table (Columns and Types)",
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def tableau_describe_hyper_table(params: HyperTableInput) -> str:
    """Show the columns of a table in a Hyper extract, one line per column.

    The first line reads `"Extract"."Extract": 1,000 rows, 5 columns`; each column
    line reads `Amount: DOUBLE, nullable`. The first 3 rows follow, cells
    separated by ` | `, NULL for a missing value; a cell longer than 40 characters
    is cut and ends with `…`, and a closing line says so.

    With field: for a text or yes/no field its values, 20 at a time, most rows
    first; for a date or number field the smallest and largest; with the number
    of different values. Values are the stored ones, not aliases, from the whole
    extract: datasource and sheet filters are not applied. For dashboard design,
    not for data analysis: no sums or other conditions.

    A .twbx with several extracts needs extract_name; without it, the reply is
    an error that lists the names.

    Args:
        params (HyperTableInput): Contains filepath, optional table_name,
            schema_name, extract_name, field, page and search.

    Returns:
        str: The table line, one line per column, then the sample rows; with
            field, the field's values. A missing or unchosen table, a field that
            can't be found or shown, and a file Hyper can't read raise ToolFailure
            from `_pick_table`, `_field_values` and `_hyper_failure`.
    """
    hyper_path, entry = _resolve_hyper_path(params.filepath, params.extract_name)
    try:
        with (
            _get_hyper_process() as hyper,
            Connection(endpoint=hyper.endpoint, database=hyper_path) as conn,
        ):
            if params.field is not None:
                return _field_values(conn, params, entry)
            schema = params.schema_name or "Extract"
            target_table = _pick_table(conn, schema, params.table_name)

            table_def = conn.catalog.get_table_definition(target_table)
            row_count = conn.execute_scalar_query(
                f"SELECT COUNT(*) FROM {target_table}"  # noqa: S608  # TableName escapes the name
            )

            columns = table_def.columns
            lines = [f"{target_table}: {row_count:,} rows, {len(columns)} columns"]
            for col in columns:
                nullable = col.nullability == col.nullability.NULLABLE
                null_text = "nullable" if nullable else "not null"
                lines.append(f"{col.name.unescaped}: {col.type}, {null_text}")

            sample_query = f"SELECT * FROM {target_table} LIMIT 3"  # noqa: S608  # TableName escapes the name
            rows = list(conn.execute_list_query(sample_query))
            any_cut = False
            if rows:
                lines.append("samples (first 3 rows):")
                lines.append(" | ".join(col.name.unescaped for col in columns))
                for row in rows:
                    cells = []
                    for value in row:
                        cell, was_cut = _cell_text(
                            "NULL" if value is None else str(value), _SAMPLE_CHARS
                        )
                        any_cut = any_cut or was_cut
                        cells.append(cell)
                    lines.append(" | ".join(cells))
            if any_cut:
                lines.append(
                    f"cells longer than {_SAMPLE_CHARS} characters are cut, marked with …"
                )

            if context.allow_sql_queries:
                lines.append(f"SQL: tableau_query_hyper, FROM {target_table}")
            return "\n".join(lines)

    except HyperException as e:
        failure = _hyper_failure(e, params.filepath, entry, hyper_path)
        raise failure from e


class HyperQueryInput(BaseModel):
    """Input for querying data from a Hyper extract."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: HyperPath
    sql: str = Field(
        ...,
        description=(
            "SQL query to execute against the Hyper file. "
            "Must be one SELECT or WITH query; refused if it contains the word 'external' "
            "or a Unicode escape (U& followed by a quote). "
            "Use double-quoted identifiers for table/column names. "
            'Example: SELECT "Category", SUM("Sales") FROM "Extract"."Extract" GROUP BY "Category" ORDER BY SUM("Sales") DESC'
        ),
        min_length=1,
    )
    limit: int = Field(
        default=100,
        description=(
            "Maximum number of rows, default 100, max 10000;"
            " a reply shows at most 1,000 lines."
        ),
        ge=1,
        le=10000,
    )
    extract_name: ExtractName = None


def enable_query_tool() -> None:
    """Register tableau_query_hyper and mark SQL as enabled; main() calls it for --allow-sql-queries."""
    context.allow_sql_queries = True
    mcp.add_tool(
        tableau_query_hyper,
        name="tableau_query_hyper",
        annotations=ToolAnnotations(
            title="Query Hyper Extract Data with SQL",
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=False,
        ),
    )


# Not decorated: only enable_query_tool() registers it, so SQL is off by default.
async def tableau_query_hyper(params: HyperQueryInput) -> str:
    """Run a SQL query against a Tableau Hyper extract file and return results.

    The query must be one SELECT or WITH query. It is refused if it contains
    the word `external` (which reads files) or a Unicode escape (`U&` followed
    by a quote).

    Use double-quoted identifiers for table and column names. The default
    table in Tableau extracts is usually "Extract"."Extract".

    Safety: The query runs on a temporary copy of the extract, so the file is never
    changed. At most 'limit' rows (default 100) are returned, even if the query has
    its own larger LIMIT.

    The reply is a header line, then one line per row, cells separated by ` | `.
    Numbers are not rounded; a cell over 50 characters is cut and ends with `…`.

    A .twbx with several extracts needs extract_name; without it, the reply is
    an error that lists the names.

    Examples:
        - SELECT "Category", SUM("Sales") as total FROM "Extract"."Extract" GROUP BY "Category"
        - SELECT COUNT(*) FROM "Extract"."Extract" WHERE "Profit" < 0

    Args:
        params (HyperQueryInput): Contains filepath, sql query, row limit and
            optional extract_name.

    Returns:
        str: The header line, one line per row, then the row count.

    Raises:
        ToolFailure: If the query is refused, the extract can't be copied for it, or
            Hyper can't run it; the message says why, with a hint for a missing name or
            a syntax error.
    """
    sql = params.sql.strip().rstrip(";")
    reason = _check_sql(sql)
    if reason:
        raise ToolFailure(f"Query refused: {reason}")

    hyper_path, entry = _resolve_hyper_path(params.filepath, params.extract_name)
    query_path = ""
    # Set once the copy is open: a later HyperException comes from the SQL, not the file
    opened = False
    try:
        # Second layer behind _check_sql: Hyper itself refuses files outside the copy's
        # folder. If Hyper does not start with these settings, the query does not run.
        with (
            tempfile.TemporaryDirectory() as tmpdir,
            _get_hyper_process(
                {"external_file_blacklist": "*", "database_dir_whitelist": tmpdir}
            ) as hyper,
        ):
            query_path = shutil.copy(hyper_path, tmpdir)
            with Connection(endpoint=hyper.endpoint, database=query_path) as conn:
                opened = True
                # Execute the query and read at most `limit` rows
                with conn.execute_query(sql) as result:
                    col_names = [
                        column.name.unescaped for column in result.schema.columns
                    ]
                    rows = list(itertools.islice(result, params.limit))

                if not rows:
                    return "Query returned 0 rows."

                cells = [[_format_cell(v) for v in row] for row in rows]
                lines = [" | ".join(col_names)]
                lines += [" | ".join(text for text, _ in row) for row in cells]
                count = f"{len(rows)} rows"
                if len(rows) == params.limit:
                    count += (
                        f", limited to {params.limit};"
                        " for more, aggregate or page with LIMIT/OFFSET"
                    )
                lines.append(count)
                if any(was_cut for row in cells for _, was_cut in row):
                    lines.append(
                        f"cells longer than {_CELL_CHARS} characters are cut, marked with …"
                    )
                return "\n".join(lines)

    except OSError as e:
        # The temp folder or the copy of the extract; its path stays out of the message.
        where = f"'{params.filepath}'" + (f", extract '{entry}'" if entry else "")
        reason = e.strerror or type(e).__name__
        failure = ToolFailure(f"Could not prepare {where} for the query: {reason}")
        raise failure from e
    except HyperException as e:
        failure = _hyper_failure(
            e, params.filepath, entry, hyper_path, query_path, query=opened
        )
        error_msg = str(e).lower()
        # Provide helpful hints for common errors
        if "does not exist" in error_msg:
            hinted = ToolFailure(
                f"{failure}\n\n"
                f"**Hint:** Use `tableau_list_hyper_tables` to see available tables, "
                f"and `tableau_describe_hyper_table` to see column names. "
                f"Table and column names are case-sensitive and must be double-quoted."
            )
            raise hinted from e
        if "syntax error" in error_msg:
            syntax_hint = (
                "**Hint:** Use double-quoted identifiers for names: "
                '`SELECT "Column" FROM "Schema"."Table"`'
            )
            hinted = ToolFailure(f"SQL Syntax Error: {failure}\n\n" + syntax_hint)
            raise hinted from e
        raise failure from e


def _check_sql(sql: str) -> str | None:
    """Return why the query is refused, or None if it may run.

    Hyper's SQL can read and write files elsewhere on disk. Three rules close the
    known ways:

    - The first keyword after whitespace and comments must be SELECT or WITH, so
      COPY, CREATE DATABASE and ATTACH DATABASE are refused.
    - The whole word `external` is refused anywhere, quoted or not: the table
      function `external(...)` reads any file.
    - A Unicode escape (`u&` directly followed by a quote) is refused anywhere:
      it can spell `external` without the word appearing in the text.

    Returns:
        The reason, without an "Error:" prefix, or None.
    """
    if not _FIRST_KEYWORD.match(sql):
        return "it must start with SELECT or WITH."
    if _EXTERNAL.search(sql):
        return "it contains the word 'external', which reads files."
    if _UNICODE_ESCAPE.search(sql):
        return "it contains a Unicode escape (U& followed by a quote)."
    return None


def _cut(text: str, limit: int) -> tuple[str, bool]:
    """Cut `text` to `limit` characters, marked with a trailing `…`.

    Returns:
        The text, and whether it was cut.
    """
    if len(text) > limit:
        return text[:limit] + "…", True
    return text, False


def _cell_text(text: str, limit: int) -> tuple[str, bool]:
    r"""Cut `text` with `_cut`, then escape what would break a pipe-separated row.

    A line break would end the row and a `|` would read as a cell border, so they
    are written as `\n`, `\r` and `\|`. The cut comes first, so it never splits
    an escape.

    Returns:
        The cell text, and whether it was cut.
    """
    cut, was_cut = _cut(text, limit)
    escaped = cut.replace("\r", "\\r").replace("\n", "\\n").replace("|", "\\|")
    return escaped, was_cut


def _format_cell(value: object) -> tuple[str, bool]:
    """Format one query result value as a cell of a pipe-separated row.

    No thousands separators: a year or an id must read as written. Numbers are not
    rounded: `str` of a float is its shortest exact form, and a Decimal prints as stored.
    Booleans are checked before int because bool is a subclass of int. Only text is cut
    and escaped, with `_cell_text`.

    Returns:
        The cell text, and whether it was cut.
    """
    if value is None:
        return "NULL", False
    if isinstance(value, bool):
        return ("true" if value else "false"), False
    if isinstance(value, int | float):
        return str(value), False
    return _cell_text(str(value), _CELL_CHARS)
