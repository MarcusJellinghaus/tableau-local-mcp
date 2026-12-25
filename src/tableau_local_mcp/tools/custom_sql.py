"""MCP tool that lists the Custom SQL and Initial SQL queries of a workbook."""

import os

from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field, field_validator

from tableau_local_mcp.app import mcp
from tableau_local_mcp.workbook_io import _parse_workbook


class CustomSqlInput(BaseModel):
    """Input for listing custom SQL queries in a workbook."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )

    @field_validator("filepath")
    @classmethod
    def validate_filepath(cls, v: str) -> str:
        """Check that the path names a .twb or .twbx file.

        Returns:
            The path unchanged.

        Raises:
            ValueError: If the path has another extension.
        """
        if not v.endswith((".twb", ".twbx")):
            raise ValueError("File must be a .twb or .twbx file")
        return v


@mcp.tool(
    name="tableau_list_custom_sql",
    annotations=ToolAnnotations(
        title="List Custom SQL Queries",
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def tableau_list_custom_sql(params: CustomSqlInput) -> str:
    """Extract and display all Custom SQL queries from datasource connections.

    Finds every <relation type='text'> element in the workbook, which represents
    a Custom SQL query used as a datasource table. Shows the datasource name,
    the relation/table alias, and the full SQL text.

    Also detects Initial SQL statements configured on connections.

    Args:
        params: Contains filepath to the workbook.

    Returns:
        str: Markdown-formatted list of all Custom SQL queries found.
    """
    try:
        tree = _parse_workbook(params.filepath)
        root = tree.getroot()
        lines = [f"# Custom SQL Queries in `{os.path.basename(params.filepath)}`\n"]

        found_any = False

        for ds in root.findall(".//datasource"):
            ds_caption = ds.get("caption", ds.get("name", "unnamed"))
            ds_name = ds.get("name", "")

            if ds_name == "Parameters":
                continue

            ds_queries = []

            for rel in ds.findall(".//relation"):
                if rel.get("type") == "text" and rel.text:
                    sql_text = rel.text.strip()
                    rel_name = rel.get("name", "unnamed")
                    rel_table = rel.get("table", "")
                    ds_queries.append(
                        {
                            "name": rel_name,
                            "table": rel_table,
                            "sql": sql_text,
                        }
                    )

            for conn in ds.findall(".//connection"):
                initial_sql = conn.get("initial-sql", "")
                if initial_sql:
                    ds_queries.append(
                        {
                            "name": "(Initial SQL)",
                            "table": "",
                            "sql": initial_sql.strip(),
                        }
                    )

            if ds_queries:
                found_any = True
                lines.append(f"## Datasource: {ds_caption}\n")
                for i, q in enumerate(ds_queries, 1):
                    lines.append(f"### Query {i}: {q['name']}")
                    if q["table"]:
                        lines.append(f"**Table alias:** `{q['table']}`")
                    lines.append(f"\n```sql\n{q['sql']}\n```\n")

        if not found_any:
            lines.append(
                "_No Custom SQL queries found. All datasources use direct table references._"
            )

        return "\n".join(lines)

    except Exception as e:
        return f"Error listing custom SQL: {type(e).__name__}: {e}"
