"""MCP tool that creates a dual-axis combo chart worksheet."""

from typing import Any

from lxml import etree
from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field

from tableau_local_mcp.app import mcp
from tableau_local_mcp.dashboard_xml import _check_color
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit, _store_workbook
from tableau_local_mcp.worksheet_xml import (
    _add_dependencies,
    _mark_class,
    _new_uuid,
    _worksheet_window,
)
from tableau_local_mcp.xml_helpers import (
    _WORKBOOK_ORDER,
    _build_shelf,
    _find_datasource,
    _insert_in_order,
    _resolve_field_full,
    _table_style_rule,
)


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
        default="Bar",
        description=(
            "Mark type for first measure: Automatic, Bar, Line, Area, Circle, Square, "
            "Shape, Pie, Gantt Bar, Text, Map, Polygon, Density"
        ),
    )
    measure_1_color: str | None = Field(
        default=None, description="#RRGGBB colour for first measure"
    )
    measure_2: str = Field(..., description="Second measure field (e.g., 'Profit')")
    measure_2_mark: str = Field(
        default="Line", description="Mark type for second measure, as for the first"
    )
    measure_2_color: str | None = Field(
        default=None, description="#RRGGBB colour for second measure"
    )
    synchronize_axes: bool = Field(
        default=True, description="Whether to synchronize the two measure axes"
    )


def _measure_pane(
    panes: etree._Element, pane_id: str, ref: str, mark_class: str, color: str | None
) -> None:
    """Add the pane of one measure: its axis, mark class and, if given, mark colour."""
    pane = etree.SubElement(panes, "pane")
    pane.set("id", pane_id)
    pane.set("selection-relaxation-option", "selection-relaxation-allow")
    pane.set("y-axis-name", ref)
    etree.SubElement(etree.SubElement(pane, "view"), "breakdown", value="auto")
    etree.SubElement(pane, "mark", {"class": mark_class})
    if color:
        rule = etree.SubElement(etree.SubElement(pane, "style"), "style-rule")
        rule.set("element", "mark")
        etree.SubElement(rule, "format", attr="mark-color", value=color)


@mcp.tool(
    name="tableau_create_combo_chart",
    annotations=ToolAnnotations(
        title="Create Combo Chart (Dual Axis)", readOnlyHint=False
    ),
)
async def tableau_create_combo_chart(params: CreateComboChartInput) -> str:
    """Create a new dual-axis combo chart worksheet.

    Both measures go on the rows shelf, folded into a dual axis (synchronized when
    synchronize_axes is set); each measure gets its own pane with its mark type and
    optional #RRGGBB colour. The dimensions go on the columns shelf.

    Returns:
        Markdown summary of the new worksheet, or a one-line error message.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        root = tree.getroot()

        ds, _ = _find_datasource(tree, params.datasource_name)
        ds_name = ds.get("name", "")

        existing_names = [w.get("name", "") for w in root.findall(".//worksheet")]
        if params.worksheet_name in existing_names:
            return f"Error: Worksheet '{params.worksheet_name}' already exists."

        dims: list[dict[str, Any]] = []
        for dim in params.dimensions:
            fd = _resolve_field_full(dim, ds, ds_name)
            if not fd:
                return f"Error: Dimension field '{dim}' could not be resolved."
            dims.append(fd)

        m1 = _resolve_field_full(params.measure_1, ds, ds_name)
        if not m1:
            return f"Error: Measure '{params.measure_1}' could not be resolved."
        m2 = _resolve_field_full(params.measure_2, ds, ds_name)
        if not m2:
            return f"Error: Measure '{params.measure_2}' could not be resolved."

        try:
            mark_1 = _mark_class(params.measure_1_mark)
            mark_2 = _mark_class(params.measure_2_mark)
            for color in (params.measure_1_color, params.measure_2_color):
                if color:
                    _check_color(color)
        except ValueError as e:
            return f"Error: {e}"

        worksheets = root.find("worksheets")
        if worksheets is None:
            worksheets = _insert_in_order(root, "worksheets", _WORKBOOK_ORDER)
        ws = etree.SubElement(
            worksheets,
            "worksheet",
            nsmap={"user": "http://www.tableausoftware.com/xml/user"},
        )
        ws.set("name", params.worksheet_name)
        table = etree.SubElement(ws, "table")
        view = etree.SubElement(table, "view")
        _add_dependencies(view, ds, [*dims, m1, m2])
        etree.SubElement(view, "aggregation", value="true")

        m1_ref = m1["qualified_ref"]
        m2_ref = m2["qualified_ref"]

        # Dual axis: the second measure's axis folds onto the first one
        space = etree.SubElement(_table_style_rule(table, "axis"), "encoding")
        space.set("attr", "space")
        space.set("class", "0")
        space.set("field", m2_ref)
        space.set("field-type", "quantitative")
        space.set("fold", "true")
        space.set("scope", "rows")
        if params.synchronize_axes:
            space.set("synchronized", "true")
        space.set("type", "space")

        panes = etree.SubElement(table, "panes")
        pane = etree.SubElement(panes, "pane")
        pane.set("selection-relaxation-option", "selection-relaxation-allow")
        etree.SubElement(etree.SubElement(pane, "view"), "breakdown", value="auto")
        etree.SubElement(pane, "mark", {"class": "Automatic"})
        _measure_pane(panes, "1", m1_ref, mark_1, params.measure_1_color)
        _measure_pane(panes, "2", m2_ref, mark_2, params.measure_2_color)

        etree.SubElement(table, "rows").text = f"({m1_ref} + {m2_ref})"
        etree.SubElement(table, "cols").text = (
            _build_shelf([d["qualified_ref"] for d in dims]) or None
        )

        etree.SubElement(ws, "simple-id").set("uuid", _new_uuid())
        _worksheet_window(root, params.worksheet_name, hidden=False)

        _store_workbook(params.filepath, tree)
        return (
            f"Successfully created combo chart '{params.worksheet_name}'.\n\n"
            f"- **Primary Measure:** {params.measure_1} ({params.measure_1_mark})\n"
            f"- **Secondary Measure:** {params.measure_2} ({params.measure_2_mark})\n"
            f"- **Synchronized:** {params.synchronize_axes}\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist."
        )

    except Exception as e:
        return f"Error creating combo chart: {type(e).__name__}: {e}"
