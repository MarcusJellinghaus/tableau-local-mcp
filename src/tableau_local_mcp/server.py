"""MCP server entry point: registers all tools and runs over stdio."""

from tableau_local_mcp.app import mcp
from tableau_local_mcp.tools import (  # noqa: F401
    actions,
    analysis_visuals,
    annotations,
    calc_fields,
    custom_sql,
    dashboard_layout,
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


def main() -> None:
    """Run the MCP server over stdio."""
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
