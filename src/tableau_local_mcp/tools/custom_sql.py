"""MCP tool that lists the Custom SQL queries of a workbook, and whether it has Initial SQL."""

from lxml import etree
from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field

from tableau_local_mcp.app import mcp
from tableau_local_mcp.describe.datasources import _read_custom_sql
from tableau_local_mcp.models_common import WorkbookPath
from tableau_local_mcp.reply_stop import _fit
from tableau_local_mcp.workbook_io import _parse_workbook


class CustomSqlInput(BaseModel):
    """Input for listing custom SQL queries in a workbook."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: WorkbookPath
    show_initial_sql: bool = Field(
        False, description="Show the text of Initial SQL, which may hold passwords"
    )


def _datasource_section(ds: etree._Element, show_initial_sql: bool) -> list[str]:
    """Return the lines of one datasource: its label, its queries, its Initial SQL.

    Initial SQL shows its length only, unless show_initial_sql, because it may hold
    passwords.

    Returns:
        The lines; [] when the datasource has no Custom SQL and no Initial SQL.
    """
    queries, initial = _read_custom_sql(ds)
    lines: list[str] = []
    for query in queries:
        suffix = f" ({query.label})" if query.label else ""
        lines += [f"{query.name}{suffix}:", f"```sql\n{query.sql}\n```"]
    for item in initial:
        brackets = f" ({item.label})" if item.label else ""
        if show_initial_sql:
            lines += [f"Initial SQL{brackets}:", f"```sql\n{item.text}\n```"]
        else:
            lines.append(
                f"Initial SQL{brackets}: {len(item.text)} characters, may hold "
                "passwords; show_initial_sql=true shows it"
            )
    if not lines:
        return []
    return [f"{ds.get('caption') or ds.get('name', '')}:", *lines]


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
    """List the Custom SQL queries of a workbook in full, per datasource. Initial SQL, which Tableau runs when it connects, is listed with its length only.

    Args:
        params: The workbook path, and whether to show the text of Initial SQL.

    Returns:
        str: Per datasource its label line, its queries and its Initial SQL lines;
        a long reply ends after a complete datasource with "N of M shown".
        "No Custom SQL or Initial SQL found." when there are none.
    """
    root = _parse_workbook(params.filepath).getroot()
    sections = [
        "\n".join(section)
        for ds in root.findall("./datasources/datasource")
        if (section := _datasource_section(ds, params.show_initial_sql))
    ]
    if not sections:
        return "No Custom SQL or Initial SQL found."
    return _fit(sections, sep="\n\n")
