"""MCP tools that create and duplicate worksheets."""

import copy
from typing import Any

from lxml import etree
from mcp_coder_utils.tool_wrapper import ToolFailure
from pydantic import BaseModel, ConfigDict, Field

from tableau_local_mcp.app import mcp, tool_labels
from tableau_local_mcp.dashboard_xml import _set_layout_title
from tableau_local_mcp.field_lookup import _add_dependencies
from tableau_local_mcp.field_refs import _resolve_sheet_field
from tableau_local_mcp.filter_xml import _measure_groupfilter, _measure_sort
from tableau_local_mcp.models_common import WorkbookPath
from tableau_local_mcp.replies import _mark_note, _reply
from tableau_local_mcp.workbook_io import _parse_workbook_for_edit, _store_workbook
from tableau_local_mcp.worksheet_xml import (
    _mark_class,
    _refuse_old_sorts,
    _set_mark_labels,
    _worksheet_window,
)
from tableau_local_mcp.xml_helpers import (
    _build_shelf,
    _check_sheet_name,
    _is_aggregated_ref,
)
from tableau_local_mcp.xml_order import (
    _SHEET_IDS,
    _WORKBOOK_ORDER,
    _add_manifest_entry,
    _add_simple_id,
    _declare_marks,
    _insert_in_order,
    _manifest_has,
    _new_uuid,
)


class CreateWorksheetInput(BaseModel):
    """Input for creating a new worksheet."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: WorkbookPath
    worksheet_name: str = Field(
        ..., description="Name for the new worksheet", min_length=1
    )
    datasource_name: str = Field(  # type: ignore[assignment]  # str | None would change the input schema
        None,
        description="Datasource name. If omitted and only one datasource exists, it is used automatically.",
    )
    rows: list[str] = Field(
        default_factory=list,
        description=(
            "Fields for the Rows shelf: display names ('Sales', 'Category') or "
            "qualified refs ('[sum:Sales:qk]'). Neighbouring continuous fields get one "
            "axis each (A + B), others nest: ['Region', 'Category'] is Region / Category."
        ),
    )
    cols: list[str] = Field(
        default_factory=list,
        description=("Fields for the Columns shelf. Same format as rows."),
    )
    mark_type: str = Field(
        "Automatic",
        description="Mark type: Automatic, Bar, Line, Area, Circle, Square, Shape, Pie, Gantt Bar, Text, Map, Polygon, Density",
    )
    color: str = Field(  # type: ignore[assignment]  # str | None would change the input schema
        None, description="Field name for Color encoding (e.g., 'Profit Ratio')"
    )
    size: str = Field(
        None, description="Field for Size; on a Pie a measure is the angle"
    )  # type: ignore[assignment]  # str | None would change the input schema
    label: str = Field(None, description="Field name for Label/Text encoding")  # type: ignore[assignment]  # str | None would change the input schema
    detail: list[str] = Field(
        default_factory=list,
        description="Field names for Detail / Level of Detail encoding",
    )
    measure_filter: list[str] = Field(
        default_factory=list,
        description="Measures, in order. Bar, Line or Area: one chart colored by Measure Names, first measure on top of a stacked bar; rows/cols take no other measure. Else a text table.",
    )
    title: str = Field(None, description="Worksheet title text")  # type: ignore[assignment]  # str | None would change the input schema
    hidden: bool = Field(
        False,
        description="True: no tab of its own, e.g. for a sheet shown only on a dashboard",
    )


_CHART_MARKS = ("Bar", "Line", "Area")


def _values_shelf(rows: list[dict[str, Any]], cols: list[dict[str, Any]]) -> str:
    """The shelf for Measure Values: 'rows' or 'cols'.

    Infos are those of _resolve_sheet_field; continuous = ci_type 'quantitative'.
    Measure Values goes opposite a lone shelf, opposite a continuous Rows field when
    Columns ends in a discrete one, and on Rows otherwise.

    Returns:
        "rows" or "cols".
    """
    if rows and not cols:
        return "cols"
    if (
        rows
        and cols
        and rows[-1]["ci_type"] == "quantitative"
        and cols[-1]["ci_type"] != "quantitative"
    ):
        return "cols"
    return "rows"


def _drop_replaced(
    resolved: dict[str, dict[str, Any]],
    replaced: str | None,
    params: CreateWorksheetInput,
) -> None:
    """Drop a replaced field's info unless another input still uses that field.

    Without its info, ``_add_dependencies`` writes no column-instance for it.
    """
    used = {
        *params.rows,
        *params.cols,
        *params.detail,
        *params.measure_filter,
        params.color,
        params.size,
        params.label,
    }
    if replaced and replaced not in used:
        resolved.pop(replaced, None)


def _select_datasource(
    root: etree._Element, datasource_name: str | None
) -> etree._Element:
    """Pick the datasource by name or caption, or the only one when none is named.

    Returns:
        The datasource element.

    Raises:
        ToolFailure: If there is no datasource, the named one is missing, or several
            exist and none is named; the message says why.
    """
    datasources = [
        ds
        for ds in root.findall("./datasources/datasource")
        if ds.get("name", "") != "Parameters"
    ]
    if not datasources:
        raise ToolFailure("No datasources found in workbook.")
    names = [f"{ds.get('caption', '')} ({ds.get('name', '')})" for ds in datasources]
    if datasource_name:
        for ds in datasources:
            if (
                ds.get("name") == datasource_name
                or ds.get("caption") == datasource_name
            ):
                return ds
        raise ToolFailure(f"Datasource not found. Available: {', '.join(names)}")
    if len(datasources) == 1:
        return datasources[0]
    raise ToolFailure(
        "Multiple datasources. Please specify datasource_name."
        f" Available: {', '.join(names)}"
    )


@mcp.tool(
    name="tableau_create_worksheet",
    annotations=tool_labels(
        read_only=False,
        destructive=False,
        idempotent=True,
        title="Create a New Worksheet",
    ),
)
async def tableau_create_worksheet(params: CreateWorksheetInput) -> str:
    """Create a new worksheet in a Tableau workbook.

    Builds a complete worksheet XML element with the specified fields on
    Rows/Columns shelves, mark type, and optional encodings. Also creates
    the matching <window> entry. Field names are auto-resolved to qualified
    Tableau references.

    Returns:
        One line with the new worksheet's name, and notes on what measure_filter
        replaced, a mark class written under another name, or a Pie's size written
        as its angle.

    Raises:
        ToolFailure: If a field cannot be resolved; the message says why.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()

    name = _check_sheet_name(root, params.worksheet_name)
    mark_class = _mark_class(params.mark_type)

    ds_elem = _select_datasource(root, params.datasource_name)
    ds_name = ds_elem.get("name", "")

    # Collect all fields that need resolution
    all_field_names = (
        list(params.rows)
        + list(params.cols)
        + list(params.detail)
        + list(params.measure_filter)
    )
    if params.color:
        all_field_names.append(params.color)
    if params.size:
        all_field_names.append(params.size)
    if params.label:
        all_field_names.append(params.label)

    # Resolve all fields
    resolved = {}  # field_name -> resolution dict
    errors = []
    for fname in all_field_names:
        if fname in resolved:
            continue
        info = _resolve_sheet_field(root, fname, ds_elem, ds_param=True)
        if info is None:
            errors.append(fname)
        else:
            resolved[fname] = info

    if errors:
        raise ToolFailure(f"Could not resolve fields: {', '.join(errors)}")

    # The measures of the grid in the given order, each written reference once
    measure_filter_refs: list[str] = []
    for mf in params.measure_filter:
        if resolved[mf]["ci_type"] != "quantitative":
            raise ToolFailure(f"'{mf}' is a dimension; measure_filter takes measures.")
        ref = str(resolved[mf]["qualified_ref"])
        if ref not in measure_filter_refs:
            measure_filter_refs.append(ref)
    # A chart of the measures: Measure Values on a shelf, Measure Names on Color
    chart = bool(measure_filter_refs) and mark_class in _CHART_MARKS
    if chart:
        # Measure Values holds the measures; another measure would need its own axis
        for f in [*params.rows, *params.cols]:
            info = resolved[f]
            if info["ci_type"] == "quantitative" and (
                info["column_elem"].get("role") == "measure"
                or _is_aggregated_ref(info["qualified_ref"])
            ):
                raise ToolFailure(
                    f"'{f}' is a measure; put every measure into measure_filter."
                )

    # Build the worksheet XML
    nsmap = {"user": "http://www.tableausoftware.com/xml/user"}
    ws = etree.Element("worksheet", nsmap=nsmap)
    ws.set("name", name)

    if params.title:
        _set_layout_title(ws, params.title)

    # <table>
    table = etree.SubElement(ws, "table")

    # <view>
    view = etree.SubElement(table, "view")

    # Read before the overrides below: assigning a field adds it to model_fields_set
    notes = [_mark_note(params.mark_type, mark_class)]
    label_passed = "label" in params.model_fields_set
    if measure_filter_refs:
        if chart:
            shelf = _values_shelf(
                [resolved[f] for f in params.rows], [resolved[f] for f in params.cols]
            )
            (params.rows if shelf == "rows" else params.cols).append(
                "[Multiple Values]"
            )
        else:
            # Text for a grid: a Square mark draws a square over each cell's number,
            # and Automatic could make Tableau draw bars
            if mark_class not in ("Automatic", "Text"):
                notes = [
                    f"measure_filter replaced mark type '{params.mark_type}' with Text."
                ]
            mark_class = "Text"
        # Add Measure Names to cols of a grid if not already in cols or rows
        if (
            not chart
            and "[:Measure Names]" not in params.cols
            and "[:Measure Names]" not in params.rows
        ):
            params.cols.append("[:Measure Names]")
        # Add explicit dependency if missing; internal names are bracket-free
        # like those of _resolve_field_full, since column-instance adds the brackets
        if "[:Measure Names]" not in resolved:
            resolved["[:Measure Names]"] = {
                "qualified_ref": f"[{ds_name}].[:Measure Names]",
                "internal_name": ":Measure Names",
                "qualified_name": "[:Measure Names]",
                "derivation": "None",
                "ci_type": "nominal",
                "column_elem": etree.Element(
                    "column",
                    {
                        "datatype": "string",
                        "name": "[:Measure Names]",
                        "role": "dimension",
                        "type": "nominal",
                    },
                ),
            }
        if "[Multiple Values]" not in resolved:
            resolved["[Multiple Values]"] = {
                "qualified_ref": f"[{ds_name}].[Multiple Values]",
                "internal_name": "Multiple Values",
                "qualified_name": "[Multiple Values]",
                "derivation": "None",
                "ci_type": "quantitative",
                "column_elem": etree.Element(
                    "column",
                    {
                        "datatype": "real",
                        "name": "[Multiple Values]",
                        "role": "measure",
                        "type": "quantitative",
                    },
                ),
            }
        if chart:
            # One colour per measure; the label stays as given
            replaced = params.color
            if replaced:
                notes.append(
                    f"measure_filter replaced color '{replaced}' with Measure Names."
                )
            params.color = "[:Measure Names]"
        else:
            # Force Text encoding to [Multiple Values]
            replaced = params.label
            if label_passed:
                notes.append(
                    f"measure_filter replaced label '{replaced}' with"
                    " [Multiple Values]."
                )
            params.label = "[Multiple Values]"
        _drop_replaced(resolved, replaced, params)

        # Measure Names filter, then the manual sort that sets the order of the
        # measures: <view> is empty here; <datasources> and <datasource-dependencies>
        # go in before them and <aggregation> after them, as Tableau orders them.
        mn = resolved["[:Measure Names]"]
        filter_elem = etree.SubElement(view, "filter")
        filter_elem.set("class", "categorical")
        filter_elem.set("column", mn["qualified_ref"])
        filter_elem.append(
            _measure_groupfilter(mn["qualified_name"], measure_filter_refs)
        )
        view.append(_measure_sort(mn["qualified_ref"], measure_filter_refs))
        # ws is still detached, so a refusal leaves the workbook unchanged
        if not _manifest_has(root, "SortTagCleanup"):
            _refuse_old_sorts(root, ws, "")
            _add_manifest_entry(root, "SortTagCleanup")

    # <datasources>, <datasource-dependencies> with columns and column-instances
    notes += _add_dependencies(view, ds_elem, resolved.values())

    # <aggregation>
    agg = etree.SubElement(view, "aggregation")
    agg.set("value", "true")

    # <style> (empty but required)
    etree.SubElement(table, "style")

    # <panes>
    panes = etree.SubElement(table, "panes")
    pane = etree.SubElement(panes, "pane")
    pane.set("selection-relaxation-option", "selection-relaxation-disallow")
    pane_view = etree.SubElement(pane, "view")
    bd = etree.SubElement(pane_view, "breakdown")
    bd.set("value", "auto")

    # <mark>
    mark = etree.SubElement(pane, "mark")
    mark.set("class", mark_class)
    _declare_marks(root, mark_class)

    # <encodings>
    encodings = etree.SubElement(pane, "encodings")
    if params.color and params.color in resolved:
        enc = etree.SubElement(encodings, "color")
        enc.set("column", resolved[params.color]["qualified_ref"])
    if params.size and params.size in resolved:
        size_ref = resolved[params.size]["qualified_ref"]
        # Tableau draws a pie's slices only from <wedge-size>; mark_class is read after
        # measure_filter, which may have made the mark Text
        angle = mark_class == "Pie" and _is_aggregated_ref(size_ref)
        enc = etree.SubElement(encodings, "wedge-size" if angle else "size")
        enc.set("column", size_ref)
        if angle:
            notes.append(f"Pie: size '{params.size}' is the angle.")
    label_written = bool(params.label and params.label in resolved)
    if label_written:
        enc = etree.SubElement(encodings, "text")
        enc.set("column", resolved[params.label]["qualified_ref"])
    for d in params.detail:
        if d in resolved:
            enc = etree.SubElement(encodings, "lod")
            enc.set("column", resolved[d]["qualified_ref"])
    # A <text> encoding only fills the Label shelf; Tableau draws the labels
    # only with the pane's mark-label setting, written after <encodings>
    if label_written:
        _set_mark_labels(pane, True)

    # <rows> and <cols>
    rows_el = etree.SubElement(table, "rows")
    rows_el.text = (
        _build_shelf(
            [
                (resolved[f]["qualified_ref"], resolved[f]["ci_type"] == "quantitative")
                for f in params.rows
                if f in resolved
            ]
        )
        if params.rows
        else None
    )
    cols_el = etree.SubElement(table, "cols")
    cols_el.text = (
        _build_shelf(
            [
                (resolved[f]["qualified_ref"], resolved[f]["ci_type"] == "quantitative")
                for f in params.cols
                if f in resolved
            ]
        )
        if params.cols
        else None
    )

    _add_simple_id(root, ws, _SHEET_IDS)

    # Insert worksheet into <worksheets>, created before <windows> when missing
    worksheets_parent = root.find("worksheets")
    if worksheets_parent is None:
        worksheets_parent = _insert_in_order(root, "worksheets", _WORKBOOK_ORDER)
    worksheets_parent.append(ws)

    # <window> entry
    _worksheet_window(root, name, params.hidden)

    _store_workbook(params.filepath, tree)
    return _reply(f"Created worksheet '{name}'.", *notes)


class DuplicateWorksheetInput(BaseModel):
    """Input for duplicating a worksheet."""

    filepath: WorkbookPath
    source_worksheet: str = Field(..., description="Name of the worksheet to clone")
    new_name: str = Field(
        ..., description="Name for the duplicated worksheet", min_length=1
    )
    hidden: bool = Field(
        default=False,
        description="True: no tab of its own, e.g. for a sheet shown only on a dashboard",
    )


@mcp.tool(
    name="tableau_duplicate_worksheet",
    description="Clone an existing worksheet to create a copy. Useful for creating variations of a chart with different filters or encodings.",
    annotations=tool_labels(read_only=False, destructive=False, idempotent=True),
)
async def tableau_duplicate_worksheet(params: DuplicateWorksheetInput) -> str:
    """Clone a worksheet and its window under a new name.

    Returns:
        One line with the new worksheet's name.

    Raises:
        ToolFailure: If the source worksheet is not found; the message says why.
    """
    tree = _parse_workbook_for_edit(params.filepath)
    root = tree.getroot()

    name = _check_sheet_name(root, params.new_name)

    # Find source worksheet
    source_ws = None
    for ws in root.findall(".//worksheet"):
        if ws.get("name") == params.source_worksheet:
            source_ws = ws
            break

    if source_ws is None:
        avail = [ws.get("name", "?") for ws in root.findall(".//worksheet")]
        raise ToolFailure(
            f"Worksheet '{params.source_worksheet}' not found.\n"
            f"Available: {', '.join(avail)}"
        )

    # The copy goes right after its source and gets its own uuid
    new_ws = copy.deepcopy(source_ws)
    new_ws.set("name", name)
    ws_sid = new_ws.find("simple-id")
    if ws_sid is not None:
        ws_sid.set("uuid", _new_uuid())
    source_ws.addnext(new_ws)

    # The source's window is copied likewise; a source without one gets a full window.
    # Only the source keeps "maximized": one maximized worksheet window per workbook.
    source_win = next(
        (
            w
            for w in root.findall("./windows/window[@class='worksheet']")
            if w.get("name") == params.source_worksheet
        ),
        None,
    )
    if source_win is None:
        _worksheet_window(root, name, params.hidden)
    else:
        new_win = copy.deepcopy(source_win)
        new_win.set("name", name)
        if "maximized" in new_win.attrib:
            del new_win.attrib["maximized"]
        if params.hidden:
            new_win.set("hidden", "true")
        elif "hidden" in new_win.attrib:
            del new_win.attrib["hidden"]
        win_sid = new_win.find("simple-id")
        if win_sid is not None:
            win_sid.set("uuid", _new_uuid())
        source_win.addnext(new_win)

    _store_workbook(params.filepath, tree)
    return _reply(f"Created worksheet '{name}'.")
