"""MCP tools that list, describe and query Hyper extracts."""

import itertools
import os
import re
import shutil
import tempfile

from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field, field_validator
from tableauhyperapi import Connection, TableName

from tableau_local_mcp.app import mcp
from tableau_local_mcp.hyper_engine import _get_hyper_process, _resolve_hyper_path
from tableau_local_mcp.state import context

# Possessive and atomic groups: Hyper's block comments don't nest and its line comments end
# only at \r or \n, so a backtracking match could skip a statement hidden inside a "comment".
_FIRST_KEYWORD = re.compile(
    r"(?:\s++|--[^\r\n]*+|(?>/\*.*?\*/))*+(?:select|with)\b", re.IGNORECASE | re.DOTALL
)
_EXTERNAL = re.compile(r"\bexternal\b", re.IGNORECASE)
_UNICODE_ESCAPE = re.compile(r"u&[\"']", re.IGNORECASE)


class HyperFileInput(BaseModel):
    """Input for Hyper file operations."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: str = Field(
        ...,
        description=(
            "Path to a .hyper file directly, OR a .twbx file (the .hyper inside will be found automatically). "
            "Example: '/Users/you/Documents/My Tableau Repository/Workbooks/Superstore.twbx'"
        ),
        min_length=1,
    )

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

    Works with both .hyper files directly and .twbx files (automatically
    extracts the .hyper from inside the archive).

    This is the first tool to call when exploring data in a Tableau extract.
    It shows you which tables are available so you can then use
    tableau_describe_hyper_table.

    Args:
        params (HyperFileInput): Contains filepath to .hyper or .twbx file.

    Returns:
        str: Markdown list of all schemas and tables found in the extract.
    """
    try:
        hyper_path = _resolve_hyper_path(params.filepath)

        with (
            _get_hyper_process() as hyper,
            Connection(endpoint=hyper.endpoint, database=hyper_path) as conn,
        ):
            catalog = conn.catalog

            # Get all schemas
            schemas = catalog.get_schema_names()
            lines = [f"# Tables in '{os.path.basename(params.filepath)}'\n"]

            total_tables = 0
            for schema in schemas:
                tables = catalog.get_table_names(schema)
                if tables:
                    lines.append(f"## Schema: `{schema}`\n")
                    for table in tables:
                        table_def = catalog.get_table_definition(table)
                        col_count = len(table_def.columns)
                        # Get row count
                        row_count_result = conn.execute_scalar_query(
                            f"SELECT COUNT(*) FROM {table}"  # noqa: S608  # TableName escapes the name
                        )
                        lines.append(
                            f"- **{table.name}** — {col_count} columns, "
                            f"{row_count_result:,} rows"
                        )
                        total_tables += 1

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

    except Exception as e:
        return f"Error listing Hyper tables: {type(e).__name__}: {e}"


class HyperTableInput(BaseModel):
    """Input for describing a specific table in a Hyper file."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: str = Field(
        ..., description="Path to a .hyper or .twbx file", min_length=1
    )
    table_name: str | None = Field(
        default=None,
        description="Table name to describe. If omitted and only one table exists, it is used automatically.",
    )
    schema_name: str | None = Field(
        default="Extract",
        description="Schema name (default: 'Extract', which is Tableau's default schema for extracts).",
    )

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
    Use this to understand the data structure before writing SQL queries.

    Args:
        params (HyperTableInput): Contains filepath, optional table_name and schema_name.

    Returns:
        str: Markdown table of column details with sample data.
    """
    try:
        hyper_path = _resolve_hyper_path(params.filepath)

        with (
            _get_hyper_process() as hyper,
            Connection(endpoint=hyper.endpoint, database=hyper_path) as conn,
        ):
            schema = params.schema_name or "Extract"

            # Find the table
            all_tables = conn.catalog.get_table_names(schema)
            if not all_tables:
                return f"No tables found in schema '{schema}'."

            if params.table_name is None:
                if len(all_tables) == 1:
                    target_table = all_tables[0]
                else:
                    names = [str(t) for t in all_tables]
                    return (
                        f"Multiple tables found in schema '{schema}'. "
                        f"Please specify table_name. Available: {', '.join(names)}"
                    )
            else:
                target_table = TableName(schema, params.table_name)
                # Verify it exists
                if not conn.catalog.has_table(target_table):
                    names = [str(t) for t in all_tables]
                    return (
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

    except Exception as e:
        return f"Error describing table: {type(e).__name__}: {e}"


class HyperQueryInput(BaseModel):
    """Input for querying data from a Hyper extract."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: str = Field(
        ..., description="Path to a .hyper or .twbx file", min_length=1
    )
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

    Examples:
        - SELECT "Category", SUM("Sales") as total FROM "Extract"."Extract" GROUP BY "Category"
        - SELECT "Customer Name", "Sales" FROM "Extract"."Extract" WHERE "Region" = 'West' ORDER BY "Sales" DESC
        - SELECT COUNT(*) FROM "Extract"."Extract" WHERE "Profit" < 0

    Args:
        params (HyperQueryInput): Contains filepath, sql query, and row limit.

    Returns:
        str: Query results as a Markdown table, plus row count and query info.
    """
    try:
        sql = params.sql.strip().rstrip(";")
        reason = _check_sql(sql)
        if reason:
            return f"Error: query refused: {reason}"

        hyper_path = _resolve_hyper_path(params.filepath)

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
                # Execute the query and read at most `limit` rows
                with conn.execute_query(sql) as result:
                    rows = list(itertools.islice(result, params.limit))

                if not rows:
                    return "Query returned 0 rows."

                # Try to get column names from the query result schema
                # The Hyper API returns raw tuples, so we'll infer column names
                # from the SQL SELECT clause
                col_names = _extract_column_names_from_sql(params.sql, len(rows[0]))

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
                    vals = []
                    for v in row:
                        if v is None:
                            vals.append("NULL")
                        elif isinstance(v, float):
                            vals.append(f"{v:,.2f}")
                        elif isinstance(v, int):
                            vals.append(f"{v:,}")
                        else:
                            s = str(v)
                            s = s[:50] + "..." if len(s) > 50 else s
                            vals.append(s)
                    lines.append("| " + " | ".join(vals) + " |")

                lines.append(f"\n**Query:** `{params.sql}`")
                return "\n".join(lines)

    except Exception as e:
        error_msg = str(e)
        # Provide helpful hints for common errors
        if "does not exist" in error_msg.lower():
            return (
                f"Error: {error_msg}\n\n"
                f"**Hint:** Use `tableau_list_hyper_tables` to see available tables, "
                f"and `tableau_describe_hyper_table` to see column names. "
                f"Table and column names are case-sensitive and must be double-quoted."
            )
        if "syntax error" in error_msg.lower():
            syntax_hint = (
                "**Hint:** Use double-quoted identifiers for names: "
                '`SELECT "Column" FROM "Schema"."Table"`'
            )
            return f"SQL Syntax Error: {error_msg}\n\n" + syntax_hint
        return f"Error executing query: {type(e).__name__}: {e}"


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


def _extract_column_names_from_sql(sql: str, num_cols: int) -> list[str]:
    """Best-effort extraction of column names/aliases from a SELECT statement.

    Falls back to generic Col_1, Col_2, etc.

    Returns:
        One name per result column.
    """
    try:
        # Find the SELECT ... FROM portion
        sql_upper = sql.upper().strip()
        select_idx = sql_upper.index("SELECT") + 6
        from_idx = sql_upper.index("FROM")
        select_part = sql.strip()[select_idx:from_idx].strip()

        if select_part.strip() == "*":
            return [f"Col_{i + 1}" for i in range(num_cols)]

        # Split by commas (rough — doesn't handle nested functions perfectly)
        parts = []
        depth = 0
        current = ""
        for char in select_part:
            if char == "(":
                depth += 1
            elif char == ")":
                depth -= 1
            elif char == "," and depth == 0:
                parts.append(current.strip())
                current = ""
                continue
            current += char
        parts.append(current.strip())

        names = []
        for part in parts:
            # Check for AS alias
            upper_part = part.upper()
            as_idx = upper_part.rfind(" AS ")
            if as_idx != -1:
                alias = part[as_idx + 4 :].strip().strip('"').strip("'")
                names.append(alias)
            else:
                # Use the last identifier
                clean = part.strip().strip('"')
                # For functions like SUM("Sales"), extract "Sales"
                if "(" in clean:
                    inner = clean.split("(")[-1].rstrip(")").strip().strip('"')
                    func = clean.split("(")[0].strip()
                    names.append(f"{func}({inner})")
                else:
                    # For "Schema"."Table"."Column", take last part
                    names.append(clean.split(".")[-1].strip('"'))

        # Pad or truncate to match actual column count
        while len(names) < num_cols:
            names.append(f"Col_{len(names) + 1}")
        return names[:num_cols]

    except Exception:
        return [f"Col_{i + 1}" for i in range(num_cols)]
