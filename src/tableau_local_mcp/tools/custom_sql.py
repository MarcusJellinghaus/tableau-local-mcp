"""MCP tool that lists the Custom SQL queries of a workbook, and whether it has Initial SQL."""

from lxml import etree
from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field

from tableau_local_mcp.app import mcp
from tableau_local_mcp.datasource_info import _connection_label, _real_connections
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

    Each query is listed once per (connection, name, stripped text), even when
    <object-graph> repeats it. Initial SQL shows its length only, unless
    show_initial_sql, because it may hold passwords.

    Returns:
        The lines; [] when the datasource has no Custom SQL and no Initial SQL.
    """
    labels = {
        nc.get("name", ""): _connection_label(nc)
        for nc in ds.findall("connection/named-connections/named-connection")
    }
    conns = _real_connections(ds)
    queries = dict.fromkeys(
        (
            rel.get("connection", ""),
            rel.get("name") or "unnamed",
            (rel.text or "").strip(),
        )
        for rel in ds.iter("relation")
        if rel.get("type") == "text" and (rel.text or "").strip()
    )
    lines: list[str] = []
    for connection, name, sql in queries:
        label = labels.get(connection, connection) if len(conns) > 1 else ""
        suffix = f" ({label})" if label else ""
        lines += [f"{name}{suffix}:", f"```sql\n{sql}\n```"]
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
        if not text:
            continue
        brackets = f" ({label})" if label else ""
        if show_initial_sql:
            lines += [f"Initial SQL{brackets}:", f"```sql\n{text}\n```"]
        else:
            lines.append(
                f"Initial SQL{brackets}: {len(text)} characters, may hold passwords; "
                "show_initial_sql=true shows it"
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
