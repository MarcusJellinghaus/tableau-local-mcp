"""MCP tool that lists the worksheet and datasource filters of a workbook."""

import os

from lxml import etree
from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field, field_validator

from tableau_local_mcp.app import mcp
from tableau_local_mcp.workbook_io import _parse_workbook


class ListFiltersInput(BaseModel):
    """Input for listing all filters in a workbook."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    worksheet_name: str | None = Field(
        default=None,
        description="Optional: filter results to a specific worksheet.",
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


def _parse_filter_element(filt: etree._Element) -> dict[str, str]:
    """Parse a <filter> element into a readable dict.

    Returns:
        The filter's column, class and Markdown details.
    """
    info: dict[str, str] = {
        "column": filt.get("column", "?"),
        "class": filt.get("class", "?"),
    }

    details_parts = []

    gf = filt.find("groupfilter")
    if gf is not None:
        func = gf.get("function", "")
        if func == "member":
            details_parts.append(f"Single value: `{gf.get('member', '?')}`")
        elif func == "union":
            members = []
            for sub_gf in gf.findall("groupfilter"):
                m = sub_gf.get("member")
                if m:
                    members.append(m)
            if members:
                shown = members[:10]
                details_parts.append(
                    f"Include ({len(members)} values): {', '.join(f'`{m}`' for m in shown)}"
                )
                if len(members) > 10:
                    details_parts.append(f"  _...and {len(members) - 10} more_")
        elif func == "level-members":
            level = gf.get("level", "?")
            details_parts.append(f"All members of level: `{level}`")
        elif func == "except":
            inner = gf.findall("groupfilter")
            excluded = []
            for ig in inner:
                if ig.get("function") == "union":
                    for sub in ig.findall("groupfilter"):
                        m = sub.get("member")
                        if m:
                            excluded.append(m)
                elif member := ig.get("member"):
                    excluded.append(member)
            if excluded:
                details_parts.append(
                    f"Exclude ({len(excluded)} values): {', '.join(f'`{m}`' for m in excluded[:10])}"
                )
        elif func:
            details_parts.append(f"Function: `{func}`")

    min_elem = filt.find("min")
    max_elem = filt.find("max")
    if min_elem is not None or max_elem is not None:
        min_val = min_elem.text if min_elem is not None and min_elem.text else "?"
        max_val = max_elem.text if max_elem is not None and max_elem.text else "?"
        details_parts.append(f"Range: {min_val} to {max_val}")

    if filt.get("class") == "relative-date":
        details_parts.append(
            f"Relative date: {filt.get('period-type-v2', '?')}, periods "
            f"{filt.get('first-period', '?')} to {filt.get('last-period', '?')}, "
            f"include future: {filt.get('include-future', '?')}"
        )

    include_null = filt.get("include-null", "")
    if include_null:
        details_parts.append(f"Include nulls: {include_null}")

    info["details"] = "\n  - ".join(details_parts) if details_parts else ""
    return info


@mcp.tool(
    name="tableau_list_filters",
    annotations=ToolAnnotations(
        title="List All Filters",
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    ),
)
async def tableau_list_filters(params: ListFiltersInput) -> str:
    """List all filters across worksheets and datasources in a workbook.

    Shows worksheet-level filters (quick filters, categorical, range, relative
    date, etc.) and datasource-level filters. For each filter displays the
    field, filter type, and current values/settings.

    Args:
        params: Contains filepath and optional worksheet_name to narrow scope.

    Returns:
        str: Markdown-formatted list of all filters with their configurations.
    """
    try:
        tree = _parse_workbook(params.filepath)
        root = tree.getroot()
        lines = [f"# Filters in `{os.path.basename(params.filepath)}`\n"]

        # --- Datasource-level filters ---
        ds_filters = []
        for ds in root.findall(".//datasource"):
            ds_name = ds.get("name", "")
            if ds_name == "Parameters":
                continue
            ds_caption = ds.get("caption", ds_name)
            for filt in ds.findall("./filter"):
                ds_filters.append((ds_caption, filt))

        if ds_filters:
            lines.append("## Datasource-Level Filters\n")
            for ds_cap, filt in ds_filters:
                f_info = _parse_filter_element(filt)
                lines.append(f"- **{f_info['column']}** ({ds_cap})")
                lines.append(f"  - Type: {f_info['class']}")
                if f_info.get("details"):
                    lines.append(f"  - {f_info['details']}")
            lines.append("")

        # --- Worksheet-level filters ---
        worksheets = root.findall(".//worksheet")
        if params.worksheet_name:
            worksheets = [
                ws
                for ws in worksheets
                if ws.get("name", "").lower() == params.worksheet_name.lower()
            ]
            if not worksheets:
                available = [ws.get("name", "?") for ws in root.findall(".//worksheet")]
                return f"Worksheet '{params.worksheet_name}' not found. Available: {', '.join(available)}"

        ws_with_filters = False
        for ws in worksheets:
            ws_name = ws.get("name", "unnamed")
            table = ws.find(".//table")
            if table is None:
                continue

            filters = table.findall(".//filter")
            if not filters:
                continue

            ws_with_filters = True
            lines.append(f"## Worksheet: {ws_name} ({len(filters)} filters)\n")

            for filt in filters:
                f_info = _parse_filter_element(filt)
                lines.append(f"### `{f_info['column']}`")
                lines.append(f"- **Type:** {f_info['class']}")
                if f_info.get("details"):
                    lines.append(f"- {f_info['details']}")
                lines.append("")

        if not ws_with_filters and not ds_filters:
            lines.append("_No filters found in this workbook._")

        return "\n".join(lines)

    except Exception as e:
        return f"Error listing filters: {type(e).__name__}: {e}"
