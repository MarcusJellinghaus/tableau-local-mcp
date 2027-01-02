# Tools

This MCP Server provides an extensive set of 69 tools, plus `query_extract` with `--allow-sql-queries`, categorized by their function:

| Category | Description |
|----------|-------------|
| **Structure & Metadata** | Read workbook structure, list fields, describe worksheets and dashboards, show and search the XML (`read_xml`). |
| **Calculated Fields** | Add, list, modify, and remove calculated fields with Tableau formulas. |
| **Parameters** | Add, modify, list, and remove workbook parameters (range/list/all). |
| **Sets, Groups & Bins** | Create manual/Top N sets, custom dimension groups, and numeric bin fields; change groups. |
| **Formatting & Organization** | Set number/date formats, add aliases, organize folders and hierarchies, hide fields. |
| **Worksheets & Dashboards** | Create, rename, duplicate, modify, and remove sheets/dashboards. |
| **Mark Properties & Axes** | Manage shelves, rows/cols, reference lines, annotations, tooltip texts, axes ranges. |
| **Filters & Actions** | Add/remove datasource and worksheet filters, also filters shared by several worksheets; add/remove interactive actions, also go-to-sheet and parameter actions. |
| **Hyper Data Query** | List tables and describe schema data types of extracts; run SQL against them with `--allow-sql-queries`. |

## Metadata & Inspection Tools
- `describe_workbook`: An overview of the workbook: the Tableau release, each datasource with its connections and extract, the files in a `.twbx`, one line per dashboard or story (title, size, sheets, filter cards, actions), one line per worksheet (shelves, marks, mark properties, filters; hidden, and the datasource when there are several), and the number of fields, calculated fields and parameters. With `sheet_name`, a worksheet's details with fields in short form, reference line ids, shared filters, the fit of its own tab, the dashboards and stories that show it and its calculated fields, or a dashboard's items with ids, positions and the fit of each sheet there, and its actions.
- `read_xml`: Show the XML of one part of a workbook (a worksheet, dashboard or story, datasource or other top-level element), or find plain text in it with `search`, with secrets hidden; a long result is cut and `first_line` continues it.
- `list_fields`: List a datasource's field names, grouped by role and data type, with bins, groups, a count per number format and the hierarchies; `field_name` shows each matching field's internal name, role, type, format, its hierarchy and, for a calculated field, bin or group, its formula or source field.
- `list_field_dependencies`: List every place a field, parameter or set is used, also through formulas; an unknown name is an error.
- `list_tooltips`: One line with how many worksheets use the default tooltip, plus the names of those with a custom tooltip or no view; with `worksheet_name`, that sheet's tooltip text and Viz in Tooltip sheets.

## Calculated Fields & Parameters
- `add_calculated_field`: Add a calculated field, also a table calculation (running total, rank, moving average, percent of total); `compute_using` names the fields it computes along.
- `modify_calculated_field`: Change the formula, data type or `compute_using` of an existing calculated field; its name, other settings and uses stay.
- `remove_calculated_field`: Remove a calculated field from a datasource.
- `list_parameters`: One line per parameter (type, current value, range or number of list values); with `parameter_name`, the internal name and every list value of the matching parameters.
- `add_parameter`: Add a new parameter to a Tableau workbook.
- `modify_parameter`: Modify an existing parameter's value, range, or allowed values.
- `remove_parameter`: Remove a parameter from a Tableau workbook, with its parameter controls on dashboards. Any other use still refuses.

## Sets, Groups, and Bins
- `list_sets`: One line per set (manual with its member count, Top N, bin); with `set_name`, every member of the matching sets.
- `add_set`: Add a set to a datasource in a Tableau workbook.
- `modify_set`: Change the members or Top N settings of an existing set in place.
- `remove_set`: Remove a set from a datasource.
- `add_group`: Add a custom group to a datasource (combines dimension values into named groups).
- `add_bin`: Add a bin field to a datasource (groups numeric values into ranges).
- `modify_group`: Rename or remove the labels of a group, and move or remove its members; filters, colours, sorts and sets follow the labels.

## Organization & Formatting
- `modify_field_format`: Set the number or date format on a field in a datasource.
- `add_alias`: Add, change or remove aliases (display names for values) of a field; existing aliases are kept.
- `modify_folder`: Set the fields of a folder in a datasource; fields leave their old folder, hierarchies stay.
- `modify_hierarchy`: Create, change or remove a hierarchy (drill path) of dimensions; fields leave their folder or old hierarchy.
- `modify_field`: Rename a field and set its description, hidden flag, default aggregation, role, geographic role and bin size.

## Filters & Actions
- `list_filters`: One line per worksheet and datasource filter with its number of values; with `worksheet_name`, that sheet's filters and those of its datasources with every value.
- `add_data_source_filter`: Add a pre-filter at the datasource level.
- `remove_data_source_filter`: Remove a datasource-level filter.
- `add_worksheet_filter`: Add a categorical or quantitative filter to a worksheet; a range on a measure filters the total per mark or single rows (`apply_to`). A categorical filter can be shared by several worksheets (`shared_worksheet_names`).
- `add_relative_date_filter`: Add a relative date filter to a worksheet.
- `remove_worksheet_filter`: Remove a filter from a worksheet.
- `list_actions`: One line per action: type, activation, source and target sheets, what it sets, field mappings or a highlight's fields, URL and clearing.
- `add_action`: Add a filter, highlight, URL, go-to-sheet or change-parameter action to a dashboard; a highlight can light up only chosen fields.
- `remove_action`: Remove an action from the workbook by name.

## Worksheets & Mark Properties
- `create_worksheet`: Create a new worksheet in a Tableau workbook; `measure_values` builds a table of measures whose columns keep the given order (dimensions are refused); with mark type Bar, Line or Area it builds one chart of the measures instead, coloured by Measure Names, the first measure on top of a stacked bar.
- `duplicate_worksheet`: Clone an existing worksheet to create a copy.
- `remove_worksheet`: Remove a worksheet with its window, dashboard items and preview image, the previews of the dashboards that showed it, and the actions left without sheets. The workbook's only worksheet can't be removed.
- `modify_worksheet`: Change a worksheet's settings in one call: its name (window, preview image, dashboard items and actions follow), mark type, size mode (`fit`), whether its tab is shown, and its title (`title`, `hide_title`, `title_font_*`; `title=''` deletes the sheet's own title). Inputs left out keep their setting.
- `modify_shelves`: Change what is on Rows and Columns: `rows` and `columns` replace a shelf (`[]` clears it), `add_rows` and `add_columns` add to its end and keep what Tableau wrote there, `swap` swaps the two shelves, and `measure_values` replaces the measures of a Measure Names table or chart and their order; the reply names what was added and removed. Fields may come from any datasource of the workbook. Months are `mn:Order Date:ok` (all years together) or `tmn:Order Date:qk` (a timeline); the error for `MONTH(…)` on a date field, here and in `create_worksheet` and `create_combo_chart`, names both.
- `add_mark_property`: Assign fields to visual shelves (Color, Size, Angle of a pie's slices, Label, Detail, Tooltip, Shape). The reply names a replaced field and the new one, or says `No change`. A field it replaces on Color, Size or Shape loses its legends, on dashboards and on the sheet. The reply says when the sheet shows no legend for a field on these three.
- `remove_mark_property`: Remove a field from a mark property of a worksheet, with its legends on dashboards and on the sheet.
- `add_sort`: Add sorting to a worksheet field.
- `remove_sort`: Remove a sort from a worksheet.
- `add_totals`: Add Grand Totals to a worksheet.
- `modify_color_palette`: Apply a custom color palette, or one color per measure on a chart of several measures.
- `create_combo_chart`: Create a dual-axis combo chart.

## Design, Axes & Annotations
- `modify_axis`: Configure axis properties: title, range, gridlines, etc.
- `add_reference_line`: Add reference lines to continuous axes.
- `remove_reference_line`: Remove a reference line from a worksheet.
- `add_annotation`: Add a text note to a worksheet, placed at the Rows and Columns values you give.
- `remove_annotation`: Remove annotations from a worksheet.
- `modify_tooltip`: Set or replace customized tooltip text on a worksheet.
- `modify_worksheet_format`: Format worksheet fonts, shading, lines.
- `modify_workbook_format`: Apply a visual theme across worksheets and a dashboard.
- `modify_legend`: Show or hide a legend on the sheet. A legend on a dashboard comes from `add_dashboard_item`.

## Dashboards & Layouts
- `create_dashboard`: Create a new dashboard.
- `remove_dashboard`: Remove a dashboard with its window, device layouts, preview image and the actions that name it.
- `modify_dashboard`: Change a dashboard's name, title or size. Only the inputs given change. A new name is applied to its window, preview image and actions. An empty `title` deletes the own title. `size_type` is `fixed`, `automatic` or `range`; left out, `width`/`height` mean fixed and a `min_*`/`max_*` input means range, which keeps the bounds left out.
- `remove_dashboard_item`: Remove one item from a dashboard by its id. A container goes with what is inside. Removing a sheet's last zone also removes its legends and filter cards. To move a sheet, add the new place first, then remove the old one.
- `add_dashboard_item`: Add one item to a dashboard, chosen by `item_type`: a worksheet, text, title, blank, image, web page, horizontal or vertical container, filter card, parameter control or a sheet's legend (`mark_property` `color`, `size`, `shape`). Each type takes only its own inputs; others are refused. A filter card or legend needs its worksheet on the dashboard. `container_id` puts the item at the end of a horizontal/vertical container, sized only by a given `w`/`h` along it; without it, it lies on top of the layout at `x`/`y`/`w`/`h`, with a default size per type. A worksheet is also registered in the dashboard's window and keeps a hidden title hidden.
- `modify_dashboard_layout`: Replace a dashboard's whole layout with a `layout` tree of nodes, named like the item types of `add_dashboard_item`; a layout without any item is refused. Children of a container share it evenly; a child's `size` changes that: `'200px'` stays fixed, `'20%'` is converted to pixels, children without a size take the rest. Only the root takes `x`/`y`/`w`/`h`. In a column, a text, title, filter, parameter control or legend without a size keeps its own height, and so does an inner container without a worksheet beside them; an unsized `blank` takes only the room that is left. A filter or legend node needs its worksheet in the same tree. A `title` node (at most one) shows the stored title, else the dashboard's name; a `parameter` node (`parameter_name`) shows a parameter control; a `legend` node (`worksheet_name`, `mark_property` `color`, `size` or `shape`) shows that sheet's legend, and in a row takes a pixel size such as `'160px'`. Example, a 200 px filter column beside two charts of equal width: `{'type': 'horizontal_container', 'children': [{'type': 'filter', 'worksheet_name': 'Sales', 'field_name': 'Region', 'size': '200px'}, {'type': 'worksheet', 'worksheet_name': 'Sales'}, {'type': 'worksheet', 'worksheet_name': 'Profit'}]}`
- `modify_dashboard_item`: Move, resize and change the text, link or colour of one item of a dashboard, by `item_id` or `item_name`. Inputs left out stay as they are; `modify_dashboard_layout` replaces the whole layout.

## Connection & Save Tools
- `modify_connection`: Modify the connection details of a datasource.
- `modify_data_source`: Rename a datasource (its caption) and update the references to it in sheets, dashboards and actions.
- `list_custom_sql`: List the Custom SQL queries, and whether there is Initial SQL.
- `check_workbook`: Check a workbook for damage, its unsaved edits included: one line per problem with the tool that fixes it, problems from the edits apart from those already in the file.
- `save_workbook`: Save a modified workbook back to disk, or discard its unsaved edits (`discard_edits`).
- `create_workbook`: Create a new `.twbx` from one CSV file, with one datasource and an empty sheet; written at once, never over an existing file. It also writes an extract with the CSV's rows, which Tableau Public needs; numbers are stored as real, so ids of 17 or more digits lose precision.

## Hyper Data Query Tools
- `list_extract_tables`: One line per table of a .hyper extract, as `"Extract"."Extract": 5 columns, 1,000 rows`; a .twbx with several extracts gets one heading per extract.
- `describe_extract_table`: One line per column of a table, as `Amount: DOUBLE, nullable`, then the first 3 rows with cells separated by ` | `; cells longer than 40 characters are cut and marked with `…`. With `field_name`, the values of one field instead: 20 at a time, most rows first (`page` for more, `search` for values containing a text), or the smallest and largest value of a date or number field; stored values from the whole extract, filters not applied.
- `query_extract`: Run a SQL query against a Tableau Hyper extract file. The reply is a header line and one line per row, cells separated by ` | `, numbers unrounded; cells longer than 50 characters are cut and marked with `…`. Registered only with `--allow-sql-queries`.
