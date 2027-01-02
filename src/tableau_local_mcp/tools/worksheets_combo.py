"""MCP tool that creates a dual-axis combo chart worksheet."""

from typing import Any

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import ConfigDict, Field

from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.dashboard_xml import _check_color
from tableau_local_mcp.field_lookup import _add_dependencies
from tableau_local_mcp.field_refs import _month_hint, _resolve_sheet_field
from tableau_local_mcp.models_common import ToolInput, WorkbookPath
from tableau_local_mcp.replies import _FIELD_NAMES_HINT, _mark_note, _reply
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit, _store_workbook
from tableau_local_mcp.worksheet_xml import _mark_class, _worksheet_window
from tableau_local_mcp.xml_helpers import (
    _build_shelf,
    _check_sheet_name,
    _find_datasource,
    _table_style_rule,
)
from tableau_local_mcp.xml_order import (
    _SHEET_IDS,
    _WORKBOOK_ORDER,
    _add_simple_id,
    _declare_marks,
    _insert_in_order,
)


class CreateComboChartInput(ToolInput):
    """Input for creating a dual-axis combo chart."""

    model_config = ConfigDict(str_strip_whitespace=True)
    file_path: WorkbookPath
    worksheet_name: str = Field(
        ..., description="Name of the new combo chart worksheet", min_length=1
    )
    data_source_name: str | None = Field(
        default=None, description="Datasource name (auto-selected if only one)"
    )
    dimensions: list[str] = Field(
        ...,
        description="Dimension fields for the columns shelf. Months: ['mn:Order Date:ok'] (all years together), ['tmn:Order Date:qk'] (timeline)",
    )
    measure_1: str = Field(..., description="First measure field (e.g., 'Sales')")
    measure_1_mark_type: str = Field(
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
    measure_2_mark_type: str = Field(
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
    annotations=tool_labels(
        read_only=False,
        destructive=False,
        idempotent=True,
        title="Create Combo Chart (Dual Axis)",
    ),
)
async def create_combo_chart(params: CreateComboChartInput) -> str:
    """Create a new dual-axis combo chart worksheet.

    Both measures go on the rows shelf, folded into a dual axis (synchronized when
    synchronize_axes is set); each measure gets its own pane with its mark type and
    optional #RRGGBB colour. The dimensions go on the columns shelf.

    Returns:
        One line with the new worksheet's name, and a note per mark class written
        under another name, naming its measure input (measure_1 or measure_2).

    Raises:
        ToolFailure: If a dimension or measure cannot be resolved; the message says
            why.
    """
    tree = _parse_workbook_for_edit(params.file_path)
    root = tree.getroot()

    ds, _ = _find_datasource(tree, params.data_source_name)

    name = _check_sheet_name(root, params.worksheet_name)

    dims: list[dict[str, Any]] = []
    for dim in params.dimensions:
        fd = _resolve_sheet_field(root, dim, ds, data_source_parameter=True)
        if not fd:
            hint = _month_hint(root, dim, ds)
            raise ToolFailure(
                f"Dimension field '{dim}' could not be resolved."
                f" {_FIELD_NAMES_HINT}{hint}"
            )
        dims.append(fd)

    def measure(field: str) -> dict[str, Any]:
        info = _resolve_sheet_field(root, field, ds, data_source_parameter=True)
        if not info:
            hint = _month_hint(root, field, ds)
            raise ToolFailure(
                f"Measure '{field}' could not be resolved. {_FIELD_NAMES_HINT}{hint}"
            )
        return info

    m1 = measure(params.measure_1)
    m2 = measure(params.measure_2)

    mark_1 = _mark_class(params.measure_1_mark_type)
    mark_2 = _mark_class(params.measure_2_mark_type)
    for color in (params.measure_1_color, params.measure_2_color):
        if color:
            _check_color(color)

    worksheets = root.find("worksheets")
    if worksheets is None:
        worksheets = _insert_in_order(root, "worksheets", _WORKBOOK_ORDER)
    ws = etree.SubElement(
        worksheets,
        "worksheet",
        nsmap={"user": "http://www.tableausoftware.com/xml/user"},
    )
    ws.set("name", name)
    table = etree.SubElement(ws, "table")
    view = etree.SubElement(table, "view")
    notes = _add_dependencies(view, ds, [*dims, m1, m2])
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
    _declare_marks(root, mark_1, mark_2)

    etree.SubElement(table, "rows").text = f"({m1_ref} + {m2_ref})"
    # The dimensions on Columns stay nested, also continuous dates
    etree.SubElement(table, "cols").text = (
        _build_shelf([(d["qualified_ref"], False) for d in dims]) or None
    )

    _add_simple_id(root, ws, _SHEET_IDS)
    _worksheet_window(root, name, hidden=False)

    _store_workbook(params.file_path, tree)
    return _reply(
        f"Created worksheet '{name}'.",
        _mark_note(params.measure_1_mark_type, mark_1, of="measure_1"),
        _mark_note(params.measure_2_mark_type, mark_2, of="measure_2"),
        *notes,
    )
