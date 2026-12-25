"""MCP tool that creates a dual-axis combo chart worksheet."""

import os

from lxml import etree
from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field

from tableau_local_mcp.app import mcp
from tableau_local_mcp.state import _workbook_cache
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit
from tableau_local_mcp.xml_helpers import _find_datasource, _resolve_field_full


class CreateComboChartInput(BaseModel):
    """Input for creating a dual-axis combo chart."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    worksheet_name: str = Field(
        ..., description="Name of the new combo chart worksheet", min_length=1
    )
    datasource_name: str | None = Field(default=None)
    dimensions: list[str] = Field(
        ...,
        description="List of dimension fields for the columns shelf (e.g., ['Order Date'])",
    )
    measure_1: str = Field(..., description="First measure field (e.g., 'Sales')")
    measure_1_mark: str = Field(
        default="Bar", description="Mark type for first measure (e.g., 'Bar', 'Line')"
    )
    measure_1_color: str | None = Field(
        default=None, description="Hex color for first measure"
    )
    measure_2: str = Field(..., description="Second measure field (e.g., 'Profit')")
    measure_2_mark: str = Field(
        default="Line", description="Mark type for second measure"
    )
    measure_2_color: str | None = Field(
        default=None, description="Hex color for second measure"
    )
    synchronize_axes: bool = Field(
        default=True, description="Whether to synchronize the two measure axes"
    )


@mcp.tool(
    name="tableau_create_combo_chart",
    annotations=ToolAnnotations(
        title="Create Combo Chart (Dual Axis)", readOnlyHint=False
    ),
)
async def tableau_create_combo_chart(params: CreateComboChartInput) -> str:
    """Create a new dual-axis combo chart worksheet.

    This constructs a worksheet with two measures on the rows shelf,
    configured as a dual axis, with independent mark types and colors.

    Returns:
        Markdown summary of the new worksheet, or a one-line error message.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        root = tree.getroot()

        ds, ds_caption = _find_datasource(tree, params.datasource_name)
        ds_name = ds.get("name", "")

        # Check worksheet name
        existing_names = [w.get("name", "") for w in root.findall(".//worksheet")]
        if params.worksheet_name in existing_names:
            return f"Error: Worksheet '{params.worksheet_name}' already exists."

        ws = etree.Element("worksheet", name=params.worksheet_name)
        worksheets_parent = root.find("worksheets")
        if worksheets_parent is None:
            worksheets_parent = etree.SubElement(root, "worksheets")
        worksheets_parent.append(ws)
        etree.SubElement(ws, "datasource-dependencies", datasource=ds_name)

        table = etree.SubElement(ws, "table")
        view = etree.SubElement(table, "view")
        datasources_view = etree.SubElement(view, "datasources")
        etree.SubElement(
            datasources_view, "datasource", caption=ds_caption, name=ds_name
        )

        # Resolve fields
        dim_refs = []
        for dim in params.dimensions:
            fd = _resolve_field_full(dim, ds, ds_name)
            if not fd:
                return f"Error: Dimension field '{dim}' could not be resolved."
            dim_refs.append(fd["qualified_name"])

        m1 = _resolve_field_full(params.measure_1, ds, ds_name)
        if not m1:
            return f"Error: Measure '{params.measure_1}' could not be resolved."

        m2 = _resolve_field_full(params.measure_2, ds, ds_name)
        if not m2:
            return f"Error: Measure '{params.measure_2}' could not be resolved."

        # Setup Panes (Dual Axis = 2 panes)
        panes = etree.SubElement(table, "panes")

        # Pane 1 (Primary axis)
        pane1 = etree.SubElement(
            panes, "pane", {"selection-relaxation-option": "selection-relaxation-allow"}
        )
        etree.SubElement(pane1, "view")
        etree.SubElement(pane1, "mark", {"class": params.measure_1_mark})

        # Pane 2 (Secondary axis)
        pane2 = etree.SubElement(
            panes,
            "pane",
            {
                "id": "1",
                "selection-relaxation-option": "selection-relaxation-allow",
                "y-axis-name": m2["qualified_name"],
            },
        )
        etree.SubElement(pane2, "view")
        etree.SubElement(pane2, "mark", {"class": params.measure_2_mark})

        # Style rule for colors
        style = etree.SubElement(ws, "style")
        if params.measure_1_color or params.measure_2_color:
            rule_mark = etree.SubElement(style, "style-rule", {"element": "mark"})
            if params.measure_1_color:
                etree.SubElement(
                    rule_mark,
                    "format",
                    {"attr": "mark-color", "value": params.measure_1_color, "id": "0"},
                )
            if params.measure_2_color:
                etree.SubElement(
                    rule_mark,
                    "format",
                    {"attr": "mark-color", "value": params.measure_2_color, "id": "1"},
                )

        # Rows and Cols
        rows = etree.SubElement(table, "rows")
        rows.text = f"{m1['qualified_name']}, {m2['qualified_name']}"

        cols = etree.SubElement(table, "cols")
        if dim_refs:
            cols.text = ", ".join(dim_refs)

        # Synchronization
        if params.synchronize_axes:
            # Add a style-rule for axes synchronization instead of table-level format if using multiple measures
            rule_axis = etree.SubElement(style, "style-rule", {"element": "axis"})
            etree.SubElement(
                rule_axis, "format", {"attr": "sync-axes", "value": "true"}
            )

        # Window
        windows_parent = root.find("windows")
        if windows_parent is None:
            windows_parent = etree.SubElement(root, "windows")
        win = etree.SubElement(
            windows_parent,
            "window",
            {"class": "worksheet", "name": params.worksheet_name},
        )
        win_viewpoints = etree.SubElement(win, "viewpoints")
        etree.SubElement(win_viewpoints, "viewpoint", {"name": m1["qualified_name"]})

        _workbook_cache[os.path.expanduser(params.filepath)] = tree
        return (
            f"Successfully created combo chart '{params.worksheet_name}'.\n\n"
            f"- **Primary Measure:** {params.measure_1} ({params.measure_1_mark})\n"
            f"- **Secondary Measure:** {params.measure_2} ({params.measure_2_mark})\n"
            f"- **Synchronized:** {params.synchronize_axes}\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist."
        )

    except Exception as e:
        return f"Error creating combo chart: {type(e).__name__}: {e}"
