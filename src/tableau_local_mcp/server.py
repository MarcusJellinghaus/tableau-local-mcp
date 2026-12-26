"""MCP server entry point: registers all tools and runs over stdio."""

import argparse
from pathlib import Path

from tableau_local_mcp import state
from tableau_local_mcp.app import mcp
from tableau_local_mcp.tools import (  # noqa: F401
    actions,
    analysis_visuals,
    annotations,
    calc_fields,
    custom_sql,
    dashboard_layout,
    dashboard_tree,
    dashboards,
    encodings,
    field_dependencies,
    field_organization,
    field_properties,
    filters,
    filters_datasource,
    filters_worksheet,
    formatting,
    groups_bins,
    hyper,
    parameters,
    sets,
    sorts,
    themes,
    tooltips,
    workbook,
    worksheets_combo,
    worksheets_create,
    worksheets_manage,
    worksheets_modify,
)

# =============================================================================
# Main
# =============================================================================


def main(argv: list[str] | None = None) -> None:
    """Parse the command line, set the project folder and run the MCP server over stdio."""
    # argparse reports errors on stderr: stdout carries the MCP protocol.
    parser = argparse.ArgumentParser(
        prog="tableau-local-mcp",
        description="MCP server for local Tableau workbooks (.twb, .twbx, .hyper).",
    )
    parser.add_argument(
        "--project-dir",
        required=True,
        help="The project folder: the server reads and writes files only inside it.",
    )
    parser.add_argument(
        "--allow-sql-queries",
        action="store_true",
        help=(
            "Register tableau_query_hyper, which runs SQL on Hyper extracts. A query must be "
            "one SELECT or WITH and may not name 'external' or use a U& escape. This check "
            "is not a complete sandbox, so leave the flag off unless you need SQL."
        ),
    )
    args = parser.parse_args(argv)
    project_dir = Path(args.project_dir).expanduser().resolve()
    if not project_dir.is_dir():
        parser.error(f"--project-dir must be an existing folder: {args.project_dir}")
    state.context.project_dir = project_dir
    if args.allow_sql_queries:
        hyper.enable_query_tool()
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
