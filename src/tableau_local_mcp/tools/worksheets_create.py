"""MCP tools that create and duplicate worksheets."""

from lxml import etree
from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field, field_validator

from tableau_local_mcp.app import mcp
from tableau_local_mcp.dashboard_xml import _set_layout_title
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
    _insert_in_order,
    _resolve_field_full,
)


class CreateWorksheetInput(BaseModel):
    """Input for creating a new worksheet."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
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
            "Fields for the Rows shelf. Use display names ('Sales', 'Category') or "
            "qualified refs ('[sum:Sales:qk]'). Nesting: ['Region', 'Category'] puts Region / Category."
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
    size: str = Field(None, description="Field name for Size encoding (e.g., 'Sales')")  # type: ignore[assignment]  # str | None would change the input schema
    label: str = Field(None, description="Field name for Label/Text encoding")  # type: ignore[assignment]  # str | None would change the input schema
    detail: list[str] = Field(
        default_factory=list,
        description="Field names for Detail / Level of Detail encoding",
    )
    measure_filter: list[str] = Field(
        default_factory=list,
        description="Measure field names to show as a Measure Names / Measure Values text grid. Adds Measure Names to Columns, a Measure Names filter, Text = Measure Values, and forces mark type Square.",
    )
    title: str = Field(None, description="Worksheet title text")  # type: ignore[assignment]  # str | None would change the input schema
    hidden: bool = Field(
        True,
        description="Whether the window is hidden (used in dashboards). Default True.",
    )

    @field_validator("filepath")
    @classmethod
    def validate_filepath(cls, v: str) -> str:
        """Check that the path names a .twb or .twbx file.

        Returns:
            The unchanged path.

        Raises:
            ValueError: If the path has another extension.
        """
        if not v.endswith((".twb", ".twbx")):
            raise ValueError("File must be a .twb or .twbx file")
        return v


@mcp.tool(
    name="tableau_create_worksheet",
    annotations=ToolAnnotations(title="Create a New Worksheet", readOnlyHint=False),
)
async def tableau_create_worksheet(params: CreateWorksheetInput) -> str:
    """Create a new worksheet in a Tableau workbook.

    Builds a complete worksheet XML element with the specified fields on
    Rows/Columns shelves, mark type, and optional encodings. Also creates
    the matching <window> entry. Field names are auto-resolved to qualified
    Tableau references.

    Call tableau_save_workbook afterwards to persist.

    Returns:
        Markdown summary of the new worksheet, or a one-line error message.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        root = tree.getroot()

        # Check worksheet name doesn't already exist
        existing_names = [w.get("name", "") for w in root.findall(".//worksheet")]
        if params.worksheet_name in existing_names:
            return f"Error: Worksheet '{params.worksheet_name}' already exists."

        try:
            mark_class = _mark_class(params.mark_type)
        except ValueError as e:
            return f"Error: {e}"

        # Select datasource
        datasources = [
            ds
            for ds in root.findall("./datasources/datasource")
            if ds.get("name", "") != "Parameters"
        ]
        if not datasources:
            return "Error: No datasources found in workbook."

        ds_elem = None
        if params.datasource_name:
            for ds in datasources:
                if (
                    ds.get("name") == params.datasource_name
                    or ds.get("caption") == params.datasource_name
                ):
                    ds_elem = ds
                    break
            if ds_elem is None:
                names = [
                    f"{ds.get('caption', '')} ({ds.get('name', '')})"
                    for ds in datasources
                ]
                return f"Datasource not found. Available: {', '.join(names)}"
        elif len(datasources) == 1:
            ds_elem = datasources[0]
        else:
            names = [
                f"{ds.get('caption', '')} ({ds.get('name', '')})" for ds in datasources
            ]
            return f"Multiple datasources. Please specify datasource_name. Available: {', '.join(names)}"

        ds_name = ds_elem.get("name", "")
        ds_caption = ds_elem.get("caption", ds_name)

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
            info = _resolve_field_full(fname, ds_elem, ds_name)
            if info is None:
                errors.append(fname)
            else:
                resolved[fname] = info

        if errors:
            return f"Error: Could not resolve fields: {', '.join(errors)}"

        # Build the worksheet XML
        nsmap = {"user": "http://www.tableausoftware.com/xml/user"}
        ws = etree.Element("worksheet", nsmap=nsmap)
        ws.set("name", params.worksheet_name)

        if params.title:
            _set_layout_title(ws, params.title)

        # <table>
        table = etree.SubElement(ws, "table")

        # <view>
        view = etree.SubElement(table, "view")

        # Determine if we need to auto-configure Measure Names/Values
        measure_filter_refs = [
            resolved[mf]["qualified_ref"] for mf in params.measure_filter
        ]
        # Read before the overrides below: assigning a field adds it to model_fields_set
        notes: list[str] = []
        label_passed = "label" in params.model_fields_set
        mark_type_passed = "mark_type" in params.model_fields_set
        if measure_filter_refs:
            # Force Mark Type to Square for a grid
            if mark_type_passed and mark_class not in ("Automatic", "Square"):
                notes.append(
                    f"measure_filter replaced mark type '{params.mark_type}' with Square"
                )
            mark_class = "Square"
            # Add Measure Names to cols if not already in cols or rows
            if (
                "[:Measure Names]" not in params.cols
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
            # Force Text encoding to [Multiple Values]
            if label_passed:
                notes.append(
                    f"measure_filter replaced label '{params.label}' with [Multiple Values]"
                )
            params.label = "[Multiple Values]"

            # Measure Names filter: <view> is empty here; <datasources> and
            # <datasource-dependencies> go in before it and <aggregation> after it,
            # as Tableau orders them.
            NS_USER = "http://www.tableausoftware.com/xml/user"
            mn = resolved["[:Measure Names]"]
            filter_elem = etree.SubElement(view, "filter")
            filter_elem.set("class", "categorical")
            filter_elem.set("column", mn["qualified_ref"])
            gf = etree.SubElement(filter_elem, "groupfilter")
            gf.set("function", "union")
            gf.set(etree.QName(NS_USER, "op"), "manual")
            for ref in measure_filter_refs:
                sub_gf = etree.SubElement(gf, "groupfilter")
                sub_gf.set("function", "member")
                sub_gf.set("level", mn["qualified_name"])
                # lxml escapes the quotes on write; pre-escaped &quot; would be doubled
                sub_gf.set("member", f'"{ref}"')

        # <datasources>, <datasource-dependencies> with columns and column-instances
        _add_dependencies(view, ds_elem, resolved.values())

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

        # <encodings>
        encodings = etree.SubElement(pane, "encodings")
        if params.color and params.color in resolved:
            enc = etree.SubElement(encodings, "color")
            enc.set("column", resolved[params.color]["qualified_ref"])
        if params.size and params.size in resolved:
            enc = etree.SubElement(encodings, "size")
            enc.set("column", resolved[params.size]["qualified_ref"])
        if params.label and params.label in resolved:
            enc = etree.SubElement(encodings, "text")
            enc.set("column", resolved[params.label]["qualified_ref"])
        for d in params.detail:
            if d in resolved:
                enc = etree.SubElement(encodings, "lod")
                enc.set("column", resolved[d]["qualified_ref"])

        # <rows> and <cols>
        rows_el = etree.SubElement(table, "rows")
        rows_el.text = (
            _build_shelf(
                [resolved[f]["qualified_ref"] for f in params.rows if f in resolved]
            )
            if params.rows
            else None
        )
        cols_el = etree.SubElement(table, "cols")
        cols_el.text = (
            _build_shelf(
                [resolved[f]["qualified_ref"] for f in params.cols if f in resolved]
            )
            if params.cols
            else None
        )

        # <simple-id>
        sid = etree.SubElement(ws, "simple-id")
        sid.set("uuid", _new_uuid())

        # Insert worksheet into <worksheets>, created before <windows> when missing
        worksheets_parent = root.find("worksheets")
        if worksheets_parent is None:
            worksheets_parent = _insert_in_order(root, "worksheets", _WORKBOOK_ORDER)
        worksheets_parent.append(ws)

        # <window> entry
        _worksheet_window(root, params.worksheet_name, params.hidden)

        # Build summary
        shelf_info = []
        if params.rows:
            shelf_info.append(f"Rows: {', '.join(params.rows)}")
        if params.cols:
            shelf_info.append(f"Cols: {', '.join(params.cols)}")
        enc_info = []
        if params.color:
            enc_info.append(f"Color={params.color}")
        if params.size:
            enc_info.append(f"Size={params.size}")
        if params.label:
            enc_info.append(f"Label={params.label}")
        if params.detail:
            enc_info.append(f"Detail={', '.join(params.detail)}")

        # Cache modified tree
        _store_workbook(params.filepath, tree)
        return (
            f"✅ Created worksheet **{params.worksheet_name}**\n\n"
            f"**Datasource:** {ds_caption}\n"
            f"**Mark type:** {mark_class}\n"
            f"**Shelves:** {'; '.join(shelf_info) if shelf_info else 'empty'}\n"
            f"**Encodings:** {'; '.join(enc_info) if enc_info else 'none'}\n"
            f"**Fields resolved:** {len(resolved)}\n"
            + "".join(f"**Note:** {n}\n" for n in notes)
            + "\n"
            "**Important:** Call `tableau_save_workbook` to persist this change."
        )

    except Exception as e:
        return f"Error creating worksheet: {type(e).__name__}: {e}"


class DuplicateWorksheetInput(BaseModel):
    """Input for duplicating a worksheet."""

    filepath: str = Field(
        ..., description="Absolute path to a .twb or .twbx file", min_length=1
    )
    source_worksheet: str = Field(..., description="Name of the worksheet to clone")
    new_name: str = Field(
        ..., description="Name for the duplicated worksheet", min_length=1
    )
    hidden: bool = Field(
        default=True,
        description="Whether the new worksheet window is hidden (used in dashboards)",
    )


@mcp.tool(
    name="tableau_duplicate_worksheet",
    description="Clone an existing worksheet to create a copy. Useful for creating variations of a chart with different filters or encodings.",
)
async def tableau_duplicate_worksheet(params: DuplicateWorksheetInput) -> str:
    """Clone a worksheet and its window under a new name.

    Returns:
        Markdown result, or an error message.
    """
    try:
        tree = _parse_workbook_for_edit(params.filepath)
        root = tree.getroot()

        # Check new name doesn't exist
        for ws in root.findall(".//worksheet"):
            if ws.get("name") == params.new_name:
                return f"Error: Worksheet '{params.new_name}' already exists."

        # Find source worksheet
        source_ws = None
        for ws in root.findall(".//worksheet"):
            if ws.get("name") == params.source_worksheet:
                source_ws = ws
                break

        if source_ws is None:
            avail = [ws.get("name", "?") for ws in root.findall(".//worksheet")]
            return f"Error: Worksheet '{params.source_worksheet}' not found.\nAvailable: {', '.join(avail)}"

        # Deep copy the worksheet
        import copy

        new_ws = copy.deepcopy(source_ws)
        new_ws.set("name", params.new_name)

        # Insert after source worksheet
        parent = source_ws.getparent()
        if parent is not None:
            idx = list(parent).index(source_ws)
            parent.insert(idx + 1, new_ws)

        # Create window entry for the new worksheet
        windows = root.find(".//windows")
        if windows is not None:
            # Find source window for reference
            source_win = None
            for win in windows.findall("window"):
                if win.get("name") == params.source_worksheet:
                    source_win = win
                    break

            if source_win is not None:
                new_win = copy.deepcopy(source_win)
            else:
                new_win = etree.SubElement(windows, "window")
                new_win.set("class", "worksheet")

            new_win.set("name", params.new_name)
            if params.hidden:
                new_win.set("hidden", "true")
            elif "hidden" in new_win.attrib:
                del new_win.attrib["hidden"]

            # Generate new UUID for simple-id
            import uuid

            simple_id = new_win.find("simple-id")
            if simple_id is not None:
                simple_id.set("uuid", "{" + str(uuid.uuid4()).upper() + "}")
            else:
                simple_id = etree.SubElement(new_win, "simple-id")
                simple_id.set("uuid", "{" + str(uuid.uuid4()).upper() + "}")

            if source_win is not None:
                idx = list(windows).index(source_win)
                windows.insert(idx + 1, new_win)
            else:
                windows.append(new_win)

        _store_workbook(params.filepath, tree)

        return (
            f"✅ Duplicated worksheet **{params.source_worksheet}** → **{params.new_name}**\n\n"
            f"The new worksheet is an exact copy with all shelves, encodings, and filters.\n"
            f"You can now modify it using other tools.\n\n"
            f"**Important:** Call `tableau_save_workbook` to persist this change."
        )
    except Exception as e:
        return f"Error: {type(e).__name__}: {e}"
