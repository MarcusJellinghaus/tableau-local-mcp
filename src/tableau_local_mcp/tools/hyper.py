"""MCP tools that list, describe and query Hyper extracts."""

import itertools
import os
import re
import shutil
import tempfile
from typing import Annotated

from mcp.types import ToolAnnotations
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel, ConfigDict, Field, field_validator
from tableauhyperapi import Connection, HyperException, HyperProcess, TableName

from tableau_local_mcp.app import mcp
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
from tableau_local_mcp.workbook_io import _check_path

# Possessive and atomic groups: Hyper's block comments don't nest and its line comments end
# only at \r or \n, so a backtracking match could skip a statement hidden inside a "comment".
_FIRST_KEYWORD = re.compile(
    r"(?:\s++|--[^\r\n]*+|(?>/\*.*?\*/))*+(?:select|with)\b", re.IGNORECASE | re.DOTALL
)
_EXTERNAL = re.compile(r"\bexternal\b", re.IGNORECASE)
_UNICODE_ESCAPE = re.compile(r"u&[\"']", re.IGNORECASE)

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

    @field_validator("filepath")
    @classmethod
    def validate_filepath(cls, v: str) -> str:
        """Check that the path names a .hyper or .twbx file.

        Returns:
            The unchanged path.

        Raises:
            ValueError: If the path has another extension.
        """
        if not v.endswith((".hyper", ".twbx")):
            raise ValueError("File must be a .hyper or .twbx file")
        return v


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
    """List all tables and schemas in a .hyper extract file.

    Works with both .hyper files directly and .twbx files. For a .twbx with
    several extracts, the tables are grouped by file; each heading shows the
    entry name to pass as extract_name and the datasources that use it.

    This is the first tool to call when exploring data in a Tableau extract.
    It shows you which tables are available so you can then use
    tableau_describe_hyper_table.

    Args:
        params (HyperFileInput): Contains filepath to .hyper or .twbx file.

    Returns:
        str: Markdown list of all schemas and tables found in the extract.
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

    lines = [f"# Tables in '{os.path.basename(params.filepath)}'\n"]
    total_tables = 0
    # The entry and path being read, so a failure names the extract
    current: tuple[str | None, str | None] = (None, None)
    try:
        with _get_hyper_process() as hyper:
            for entry, heading, hyper_path in files:
                current = (entry, hyper_path)
                if heading:
                    lines.append(f"## Extract: {heading}\n")
                file_lines, count = _file_table_lines(hyper, hyper_path)
                lines += file_lines
                if heading and count == 0:
                    lines.append("_no tables_\n")
                total_tables += count
    except HyperException as e:
        read_entry, read_path = current
        failure = _hyper_failure(e, params.filepath, read_entry, read_path or "")
        raise failure from e

    if total_tables == 0:
        return "No tables found in this Hyper file."

    lines.append(f"\n**Total:** {total_tables} table(s)")
    if context.allow_sql_queries:
        lines.append(
            "\n_Use `tableau_describe_hyper_table` to see columns, "
            "or `tableau_query_hyper` to run SQL queries._"
        )
    else:
        lines.append("\n_Use `tableau_describe_hyper_table` to see columns._")
    return "\n".join(lines)


def _file_table_lines(hyper: HyperProcess, hyper_path: str) -> tuple[list[str], int]:
    """Open one Hyper file and return its `_table_lines`.

    Returns:
        The lines, and the number of tables they list.
    """
    with Connection(endpoint=hyper.endpoint, database=hyper_path) as conn:
        return _table_lines(conn)


def _table_lines(conn: Connection) -> tuple[list[str], int]:
    """The "## Schema" and table lines of one Hyper file, and its table count.

    Returns:
        The lines, and the number of tables they list.
    """
    catalog = conn.catalog
    lines: list[str] = []
    total_tables = 0
    for schema in catalog.get_schema_names():
        tables = catalog.get_table_names(schema)
        if tables:
            lines.append(f"## Schema: `{schema}`\n")
            for table in tables:
                table_def = catalog.get_table_definition(table)
                col_count = len(table_def.columns)
                row_count_result = conn.execute_scalar_query(
                    f"SELECT COUNT(*) FROM {table}"  # noqa: S608  # TableName escapes the name
                )
                lines.append(
                    f"- **{table.name}** — {col_count} columns, "
                    f"{row_count_result:,} rows"
                )
                total_tables += 1
    return lines, total_tables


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

    @field_validator("filepath")
    @classmethod
    def validate_filepath(cls, v: str) -> str:
        """Check that the path names a .hyper or .twbx file.

        Returns:
            The unchanged path.

        Raises:
            ValueError: If the path has another extension.
        """
        if not v.endswith((".hyper", ".twbx")):
            raise ValueError("File must be a .hyper or .twbx file")
        return v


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
    """Show column names, data types, and nullability for a table in a Hyper extract.

    Also returns the total row count and sample values for each column.
    Use this to understand the data structure.

    A .twbx with several extracts needs extract_name; without it, the reply is
    an error that lists the names.

    Args:
        params (HyperTableInput): Contains filepath, optional table_name,
            schema_name and extract_name.

    Returns:
        str: Markdown table of column details with sample data.

    Raises:
        ToolFailure: If the schema has no tables, the table is missing or not chosen
            among several, or Hyper can't read the file; the message says why.
    """
    hyper_path, entry = _resolve_hyper_path(params.filepath, params.extract_name)
    try:
        with (
            _get_hyper_process() as hyper,
            Connection(endpoint=hyper.endpoint, database=hyper_path) as conn,
        ):
            schema = params.schema_name or "Extract"

            # Find the table
            all_tables = conn.catalog.get_table_names(schema)
            if not all_tables:
                raise ToolFailure(f"No tables found in schema '{schema}'.")

            if params.table_name is None:
                if len(all_tables) == 1:
                    target_table = all_tables[0]
                else:
                    names = [str(t) for t in all_tables]
                    raise ToolFailure(
                        f"Multiple tables found in schema '{schema}'. "
                        f"Please specify table_name. Available: {', '.join(names)}"
                    )
            else:
                target_table = TableName(schema, params.table_name)
                # Verify it exists
                if not conn.catalog.has_table(target_table):
                    names = [str(t) for t in all_tables]
                    raise ToolFailure(
                        f"Table '{params.table_name}' not found in schema '{schema}'. "
                        f"Available: {', '.join(names)}"
                    )

            table_def = conn.catalog.get_table_definition(target_table)
            row_count = conn.execute_scalar_query(
                f"SELECT COUNT(*) FROM {target_table}"  # noqa: S608  # TableName escapes the name
            )

            lines = [
                f"# Table: `{target_table}`\n",
                f"**Rows:** {row_count:,}\n",
                "| # | Column | Type | Nullable |",
                "|---|--------|------|----------|",
            ]

            for i, col in enumerate(table_def.columns, 1):
                nullable = (
                    "Yes" if col.nullability == col.nullability.NULLABLE else "No"
                )
                lines.append(f"| {i} | {col.name} | {col.type} | {nullable} |")

            # Sample values (first 3 rows)
            lines.append("\n## Sample Data (first 3 rows)\n")
            col_names = [col.name.unescaped for col in table_def.columns]
            sample_query = f"SELECT * FROM {target_table} LIMIT 3"  # noqa: S608  # TableName escapes the name
            rows = list(conn.execute_list_query(sample_query))

            if rows:
                # Header
                lines.append("| " + " | ".join(col_names) + " |")
                lines.append("|" + "|".join(["---"] * len(col_names)) + "|")
                for row in rows:
                    vals = [str(v) if v is not None else "NULL" for v in row]
                    # Truncate long values
                    vals = [v[:40] + "..." if len(v) > 40 else v for v in vals]
                    lines.append("| " + " | ".join(vals) + " |")

            if context.allow_sql_queries:
                lines.append(
                    f"\n_Run SQL queries with `tableau_query_hyper`. "
                    f"Use `FROM {target_table}` in your queries._"
                )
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
        description="Maximum number of rows to return (safety limit to avoid huge outputs). Default 100, max 10000.",
        ge=1,
        le=10000,
    )
    extract_name: ExtractName = None

    @field_validator("filepath")
    @classmethod
    def validate_filepath(cls, v: str) -> str:
        """Check that the path names a .hyper or .twbx file.

        Returns:
            The unchanged path.

        Raises:
            ValueError: If the path has another extension.
        """
        if not v.endswith((".hyper", ".twbx")):
            raise ValueError("File must be a .hyper or .twbx file")
        return v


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

    A .twbx with several extracts needs extract_name; without it, the reply is
    an error that lists the names.

    Examples:
        - SELECT "Category", SUM("Sales") as total FROM "Extract"."Extract" GROUP BY "Category"
        - SELECT "Customer Name", "Sales" FROM "Extract"."Extract" WHERE "Region" = 'West' ORDER BY "Sales" DESC
        - SELECT COUNT(*) FROM "Extract"."Extract" WHERE "Profit" < 0

    Args:
        params (HyperQueryInput): Contains filepath, sql query, row limit and
            optional extract_name.

    Returns:
        str: Query results as a Markdown table, plus row count and query info.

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

                # Format as Markdown table
                lines = ["# Query Results\n"]
                lines.append(f"**Rows returned:** {len(rows)}")
                if len(rows) == params.limit:
                    lines.append(
                        f"_(Results limited to {params.limit} rows. Increase `limit` for more.)_"
                    )
                lines.append("")

                # Header
                lines.append("| " + " | ".join(col_names) + " |")
                lines.append("|" + "|".join(["---"] * len(col_names)) + "|")

                # Data rows
                for row in rows:
                    lines.append("| " + " | ".join(_format_cell(v) for v in row) + " |")

                lines.append(f"\n**Query:** `{params.sql}`")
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


def _format_cell(value: object) -> str:
    """Format one query result value for the Markdown table.

    No thousands separators: a year or an id must read as written. Booleans are checked
    before int because bool is a subclass of int.

    Returns:
        The cell text.
    """
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        return f"{value:.2f}"
    if isinstance(value, int):
        return str(value)
    text = str(value)
    return text[:50] + "..." if len(text) > 50 else text
