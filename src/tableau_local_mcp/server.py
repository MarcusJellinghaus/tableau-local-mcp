"""MCP server entry point: registers all tools and runs over stdio."""

import argparse
import logging
from importlib.metadata import version
from pathlib import Path

from mcp_coder_utils.log_utils import setup_logging

from tableau_local_mcp import state
from tableau_local_mcp.app import mcp
from tableau_local_mcp.tools import (  # noqa: F401
    actions,
    annotations,
    calc_fields,
    color_palette,
    custom_sql,
    dashboard_item_modify,
    dashboard_items,
    dashboard_layout,
    dashboards,
    describe_workbook,
    extracts,
    field_dependencies,
    field_organization,
    field_properties,
    filters,
    filters_data_source,
    filters_worksheet,
    formatting,
    groups_bins,
    mark_properties,
    parameters,
    read_xml,
    sets,
    sorts,
    tooltips,
    workbook,
    workbook_check,
    workbook_create,
    workbook_format,
    worksheet_shelves,
    worksheets_combo,
    worksheets_create,
    worksheets_manage,
)

logger = logging.getLogger(__name__)

_LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")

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
        help=(
            "The project folder: the server reads and writes files only inside it, "
            "except the log file given by --log-file."
        ),
    )
    parser.add_argument(
        "--allow-sql-queries",
        action="store_true",
        help=(
            "Register query_extract, which runs SQL on Hyper extracts. A query must be "
            "one SELECT or WITH and may not name 'external' or use a U& escape. This check "
            "is not a complete sandbox, so leave the flag off unless you need SQL."
        ),
    )
    parser.add_argument(
        "--log-level",
        type=str.upper,
        choices=_LOG_LEVELS,
        default="INFO",
        help="Logging level (default: INFO).",
    )
    parser.add_argument(
        "--log-file",
        help=(
            "Write the log to this file as JSON lines (appended) instead of stderr. "
            "Relative to the current folder; may lie outside --project-dir."
        ),
    )
    args = parser.parse_args(argv)
    project_dir = Path(args.project_dir).expanduser().resolve()
    if not project_dir.is_dir():
        parser.error(f"--project-dir must be an existing folder: {args.project_dir}")
    # Set up only after the checks above, so a failed start creates no log file.
    try:
        setup_logging(args.log_level, args.log_file)
    except OSError as exc:
        parser.error(f"--log-file cannot be opened: {args.log_file} ({exc})")
    state.context.project_dir = project_dir
    if args.allow_sql_queries:
        extracts.enable_query_tool()
    logger.info(
        "Starting tableau-local-mcp %s: project_dir=%s sql_queries=%s log_level=%s "
        "log_file=%s",
        version("tableau-local-mcp"),
        project_dir,
        "on" if args.allow_sql_queries else "off",
        args.log_level,
        args.log_file or "stderr",
    )
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
