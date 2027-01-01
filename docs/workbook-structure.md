# The logical structure of a Tableau workbook (`.twb`)

A `.twb` is one XML text file that describes a whole workbook: which data it uses, its worksheets (one chart or table each) and how the dashboards are laid out. It holds no data rows. A `.twbx` is a zip file with the `.twb` and the data.

This page explains the parts and how they depend on each other. The examples come from a demo workbook that is not in this repo. The tools that read and change workbooks are under "Tools for each part".

## The idea in one picture

```mermaid
flowchart LR
  DS["Data source<br/>connection, extract"] -->|has| F["Fields<br/>columns, calculated fields,<br/>groups, bins, sets"]
  P["Parameters"] -->|used in formulas| F
  F -->|placed on| S["Worksheets<br/>one chart or table each"]
  S -->|placed on| D["Dashboards<br/>layout of zones"]
  P -->|control shown on| D
  A["Actions<br/>click, hover, menu"] -->|connect| S
```

| Part | What it is | Connected to |
|---|---|---|
| Data source | where the data comes from | has fields |
| Field | a column of the data, or a formula | belongs to one data source; used on worksheets and in other formulas |
| Parameter | one value the viewer can change | used in formulas; its control sits on a dashboard |
| Worksheet | one chart or table | uses fields; placed on dashboards |
| Filter | limits the data shown | belongs to a worksheet, several worksheets or a data source; uses a field |
| Dashboard | a page that arranges worksheets and controls | shows worksheets, filter cards, parameter controls and legends |
| Action | what happens on a click, hover or menu choice | goes from source sheets (worksheets or dashboards) to target sheets, a web address, a parameter or a set |

It is a network, not a tree like schema → table → column in a database:

- one field can be used on many worksheets,
- one worksheet can be on several dashboards,
- one action can connect several sheets.

So two questions matter: "what is in it?" (downwards) and "where is this used?" (upwards).

## The parts in the file

```
workbook
├─ preferences                 custom colour palettes
├─ datasources
│  ├─ datasource               one per data source
│  │  ├─ connection            where the data comes from
│  │  │  └─ metadata-records   the columns as found in the source
│  │  ├─ column                a field: name, type, format, formula
│  │  ├─ group                 a set
│  │  ├─ drill-paths           hierarchies
│  │  ├─ folders-common        folders in the field list
│  │  ├─ extract               the stored copy of the data (.hyper)
│  │  │  └─ connection
│  │  │     └─ metadata-records   the columns as found in the extract
│  │  ├─ style                 colours per value of a discrete field
│  │  └─ filter                data source filters
│  └─ datasource "Parameters"  all parameters, no connection
├─ actions                     filter, highlight, link, go to sheet, …
├─ worksheets
│  └─ worksheet                one per worksheet
│     ├─ layout-options        title
│     └─ table
│        ├─ view               fields used, filters, sorts
│        ├─ style              formats of this worksheet, colours of continuous fields
│        ├─ panes / pane       mark type, colour, size, label, tooltip
│        ├─ rows               fields on Rows
│        └─ cols               fields on Columns
├─ dashboards
│  └─ dashboard                a story is stored here too
│     ├─ layout-options        title
│     ├─ size                  e.g. 1200 × 800
│     ├─ zones                 the layout, boxes inside boxes
│     └─ devicelayouts         phone and tablet versions
├─ windows                     one per worksheet and dashboard: cards, hidden or not
└─ thumbnails                  small preview pictures of the sheets
```

Only the main parts are shown. The order of the parts is fixed: Tableau's file format requires it.

## 1. Data sources and fields

**A data source** has a readable name (`caption`, here `Revenue FX Demo`) and an internal one (`name`, here `federated.qftp2…`). The rest of the file uses the internal name.

**A field** is a `column` in the data source:

| Property | Meaning | Example |
|---|---|---|
| `name` | internal name, used by almost all of the file | `[Calculation_Change_EUR]` |
| `caption` | the name people see; missing if it is the same | `Change EUR` |
| `role` | dimension (splits the data) or measure (is summed, averaged, …) | `measure` |
| `type` | `nominal` (names), `ordinal` (ordered), `quantitative` (continuous) | `quantitative` |
| `datatype` | text, number, date, true/false | `real` |
| `default-format` | number or date format | `*#,##0` |
| `calculation` inside it | the formula, for a calculated field | `[Revenue Local] - …` |

Actions are the exception to the internal name: highlight and filter actions (`field-captions`) and the placeholders in a link hold the field's `caption`.

A column of the source that nobody changed can be missing from this list. It then exists only in `metadata-records`, which stand under the data source's `connection` and also under `extract` → `connection`. A complete field list has to read `column` and `metadata-records`.

**A parameter** is a single value the viewer can change. It is stored like a field, in the special data source `Parameters`. Formulas refer to it as `[Parameters].[Parameter 1]`, not by its visible name `p Subsidiary`.

## 2. How a worksheet uses a field

A worksheet does not use a field directly. It uses the field **plus its aggregation** (how it is summarised):

```
[federated.qftp2…].[avg:Revenue Local:qk]
 data source        │   │             └─ qk continuous, ok ordered, nk names
                    │   └─ field
                    └─ aggregation
```

| Aggregation | Meaning |
|---|---|
| `sum`, `avg`, `ctd` | sum, average, count of different values |
| `none` | the value as it is |
| `usr` | the formula already contains the aggregation |
| `yr`, `qr`, `mn` | year, quarter or month as a part of the date (January of all years) |
| `tyr`, `tmn` | date cut to year or month (January 2025) |
| and others, such as `min`, `max`, `med`, `cnt`, `tqr` | smallest, largest and middle value, count, date cut to quarter; there are also forms for week and day |
| `io` | in or out: used for a set |

A group is written without such a prefix.

Two worksheets can therefore use the same field differently, for example its sum and its average.

## 3. Worksheets

A worksheet is defined by five things:

| Question | Where in the file |
|---|---|
| What is on the axes? | `rows` and `cols` |
| How is it drawn? | `mark`: Bar, Line, Text, … or Automatic |
| What do colour, size, label and tooltip show? | `encodings` |
| Which data is included? | `filter` in the `view` |
| In which order? | sorts in the `view` |

**Rows and Columns** are short formulas. `/` nests fields, `+` puts measures side by side. This gives one row per subsidiary, each with its own revenue axis:

```
rows: ([Subsidiary] / [avg:Revenue Local])
cols: [Month, cut to month]
```

**Panes** hold the mark type and the encodings. A simple worksheet has one. With several measures side by side, Tableau saves one per measure, so each can look different. One pane is enough, and the tools of this server write one.

**Several measures in one chart** use two built-in fields: `Measure Names` (which measure) and `Measure Values` (its value, `[Multiple Values]` in the file).

**Copies:** each worksheet repeats the definition of every field it uses, formulas included, in `datasource-dependencies`. The definition in the data source is the one that counts. A change has to update the copies too.

## 4. Filters

| Filter | Applies to | Where |
|---|---|---|
| Worksheet filter | one worksheet | `filter` in the worksheet |
| Shared filter | several worksheets | a `filter` in each worksheet, with the same `filter-group` number (3 or higher; Tableau doesn't share number 1) |
| Data source filter | everything that uses the data source | `filter` in the data source |
| Filter action | the target sheets, after a click or hover | `actions` |

The filter **card** on a dashboard is separate: it is only the control. The filter itself belongs to the worksheet. A parameter can also work as a filter: in the example, the field `Subsidiary Selected` compares each row with `p Subsidiary`, and three worksheets keep only the rows where it is true.

## 5. Dashboards

A dashboard is a set of boxes (`zone`), mostly nested in containers:

```
container, top to bottom
├─ title
└─ container, left to right
   ├─ container, top to bottom
   │  ├─ text
   │  ├─ worksheet  Group Growth Split
   │  └─ worksheet  Growth Split by Subsidiary
   └─ container, top to bottom
      ├─ parameter control  p Subsidiary
      ├─ worksheet  Revenue by Subsidiary (Local Currency)
      ├─ worksheet  Sales Growth by Subsidiary (Local Currency)
      └─ worksheet  EUR USD Exchange Rate
```

- **Content:** a zone holds a worksheet, container, title, text, image, blank space, filter card, parameter control or legend.
- **Position and size** (`x`, `y`, `w`, `h`) are shares of the dashboard: 100,000 is the full width or height. `fixed-size` is in pixels.
- **Inside a horizontal or vertical container**, Tableau ignores `w` and `h` of a zone.
- **A worksheet zone** only holds the worksheet's name. The chart itself stays in `worksheets`.

## 6. Actions

An action has a trigger (click, hover or menu), a source and an effect:

| Type | Effect |
|---|---|
| Filter | filters the target sheets |
| Highlight | highlights matching marks |
| Link | opens a web address |
| Go to sheet | opens another worksheet or dashboard |
| Parameter, set | changes a parameter's value or a set's members |

Source and target are named by worksheet or dashboard. Actions are stored once for the workbook, not inside a dashboard.

## 7. Colours

| What | Where |
|---|---|
| Custom palette | `preferences` |
| Colour per value of a discrete field, e.g. Berlin = blue | `style` in the data source, so it is the same on every worksheet |
| Colours of a continuous field | `style` in the worksheet |
| One colour for a whole worksheet | `style` in the worksheet |

## What depends on what

The parts refer to each other by name. This decides what a change affects:

| Change | Also affected |
|---|---|
| Visible name (`caption`) of a field | the copies in the worksheets, highlight and filter actions, and the placeholders in links; other references use the internal name |
| Formula of a field | the copies in the worksheets, and every field whose formula uses it |
| Remove a field | formulas, worksheets, filters, colours, filter cards and legends. `remove_calculated_field(field_name)` refuses while the field is used |
| Rename a worksheet | dashboard zones, its window, its thumbnail, actions |
| Remove a worksheet | the same places. `remove_worksheet(worksheet_name)` also removes an action that is left without sheets |

## Tools for each part

How to read these tables:

- Every tool also needs `file_path`. Many tools take `data_source_name`; it is needed when the workbook has several data sources.
- Calls are written `<tool>(<input>, <input>?)`: `?` marks an optional input, a closing `…` means the tool has more inputs. Only the key inputs are listed. In "Find and read", a call shows only the inputs used in that column, without a closing `…`. `tests/test_workbook_structure.py` checks the calls against the tools.
- Changes stay in memory until `save_workbook()`. Exception: `create_workbook(csv_path)` writes its file at once.

### Find and read

| Part | List all | Details of one |
|---|---|---|
| Workbook | `describe_workbook()` | `check_workbook()` looks for damage |
| Data source | `describe_workbook()` | `list_custom_sql()` for its SQL |
| Field, calculated field, group, bin | `list_fields()` | `list_fields(field_name?)` |
| Set | `list_sets()` | `list_sets(set_name?)` |
| Parameter | `list_parameters()` | `list_parameters(parameter_name?)` |
| Worksheet | `describe_workbook()` | `describe_workbook(sheet_name?)`, `list_tooltips(worksheet_name?)` |
| Filter | `list_filters()` | `list_filters(worksheet_name?)` |
| Dashboard | `describe_workbook()` | `describe_workbook(sheet_name?)`, with the item ids |
| Action | `list_actions()` | the list already shows everything |
| Stored data | `list_extract_tables()` | `describe_extract_table(table_name?, field_name?)` |

A worksheet's details name its calculated fields; their formulas come from `list_fields(field_name?)`.

The XML itself, secrets hidden: `read_xml(search?, worksheet_name?, dashboard_name?, data_source_name?, part?, first_line?)`, with exactly one of the four part inputs, or `search` with at most one of them.

Upwards: `list_field_dependencies(field_name)` lists every place that uses a field, parameter or set.

### Create, change, delete

| Part | Create | Change | Delete |
|---|---|---|---|
| Workbook | `create_workbook(csv_path)` | `save_workbook(create_backup?, discard_edits?)` | – |
| Data source | only with `create_workbook(csv_path)` | `modify_data_source(data_source_name, new_name)`, `modify_connection(server?, file_name?, …)` | – |
| Field from the data | – | `modify_field(field_name, new_name?, role?, aggregation?, hidden?, …)`, `modify_field_format(field_name, format_string)`, `add_alias(field_name, aliases)` | – (hide it instead) |
| Calculated field | `add_calculated_field(field_name, formula, data_type?, compute_using?)` | `modify_calculated_field(field_name, formula?, data_type?, compute_using?)`; name and format as above | `remove_calculated_field(field_name)` |
| Group | `add_group(group_name, field_name, groups)` | `modify_group(field_name, rename_groups?, remove_groups?, move_members?, remove_members?)`; the name: `modify_field(field_name, new_name?, …)` | `remove_calculated_field(field_name)` |
| Bin | `add_bin(field_name, bin_size, bin_name?)` | `modify_field(field_name, bin_size?, new_name?, …)`; a size set by a parameter: `modify_parameter(parameter_name, current_value?, …)` | `remove_calculated_field(field_name)` |
| Set | `add_set(set_name, field_name, members?, top_n?, top_by_field?, …)`: either `members`, or `top_n` with `top_by_field` | `modify_set(set_name, add_members?, remove_members?, …)` | `remove_set(set_name)` |
| Folder | `modify_folder(folder_name, field_names)` | the same tool; the list replaces the old one | an empty list clears it |
| Hierarchy | `modify_hierarchy(hierarchy_name, field_names)` | the same tool; the list replaces the old one | an empty list removes it |
| Parameter | `add_parameter(parameter_name, current_value, data_type?, allowable_values?, values?, …)` | `modify_parameter(parameter_name, current_value?, values?, …)` | `remove_parameter(parameter_name)` |
| Worksheet | `create_worksheet(worksheet_name, rows?, columns?, mark_type?, color?, …)`, `create_combo_chart(worksheet_name, dimensions, measure_1, measure_2, …)`, `duplicate_worksheet(worksheet_name, new_name, …)` | see the next table | `remove_worksheet(worksheet_name)` |
| Worksheet filter | `add_worksheet_filter(worksheet_name, field_name, shared_worksheet_names?, filter_type?, mode?, values?, …)`, `add_relative_date_filter(worksheet_name, field_name, period_type, range_type, …)` | add it again: it replaces the old one; a shared filter needs all its sheets named | `remove_worksheet_filter(worksheet_name, field_name?)` |
| Data source filter | `add_data_source_filter(field_name, include_values?, min_value?, …)` | add it again: it replaces the old one | `remove_data_source_filter(field_name?)` |
| Dashboard | `create_dashboard(dashboard_name, worksheets?, layout?, width?, height?, …)`; `worksheets` is a list of objects such as `{"worksheet_name": "Sales"}` | see the table after next | `remove_dashboard(dashboard_name)` |
| Action | `add_action(dashboard_name, action_name, action_type, source_worksheets, target_worksheets?, target_sheet_name?, parameter_name?, field_name?, aggregation?, url?, …)`; filter and highlight need `target_worksheets`, go to sheet needs `target_sheet_name`, change parameter needs `parameter_name` and `field_name`, a link needs `url` | remove it and add it again | `remove_action(action_name)` |

**Careful:** the tools that remove filters, sorts, reference lines and annotations remove **all** of them only with `remove_all=true`.

### Change a worksheet

All of these need `worksheet_name`. `modify_worksheet(…)` changes only the inputs given; several in one call are fine, the rename runs last.

| What | Tool | Undo |
|---|---|---|
| Name, mark type, fit, tab | `modify_worksheet(new_name?, mark_type?, fit?, hidden?)` | – |
| Rows, Columns | `modify_shelves(rows?, columns?, add_rows?, add_columns?, swap?, measure_values?, …)` | – |
| Colour, size, label, detail | `add_mark_property(mark_property, field_name, aggregation?)` | `remove_mark_property(mark_property)` |
| Colours | `modify_color_palette(palette_name?, custom_colors?, mark_color?, …)`: one of the three | – |
| Sorting | `add_sort(field_name, direction?, sort_type?, …)` | `remove_sort(field_name?)` |
| Reference line | `add_reference_line(axis_field, formula?, …)` | `remove_reference_line(reference_line_id?)` |
| Note on the chart | `add_annotation(text, …)` | `remove_annotation(text?)` |
| Totals | `add_totals(row_grand_totals?, column_grand_totals?)` | `add_totals(row_grand_totals?, column_grand_totals?)` with both false |
| Title | `modify_worksheet(title?, hide_title?, title_font_name?, title_font_size?, title_font_color?)`; `title=''` deletes the sheet's own title | – |
| Tooltip | `modify_tooltip(tooltip_lines)` | – |
| Axis, legend, look | `modify_axis(field_name?, title?, …)`, `modify_legend(mark_property, visible?)`, `modify_worksheet_format(…)` | – |

### Change a dashboard

All of these need `dashboard_name`.

| What | Tool |
|---|---|
| Name | `modify_dashboard(new_name?, …)` |
| Whole layout | `modify_dashboard_layout(layout)` replaces the old layout |
| Title | `modify_dashboard(title?, …)`; `title=''` deletes the dashboard's own title |
| Add a worksheet, filter card, legend, parameter control, text, title, image, web page, blank space or container | `add_dashboard_item(item_type, worksheet_name?, field_name?, mark_property?, parameter_name?, text?, url?, container_id?, …)`: each `item_type` takes only its own inputs. A filter card or legend needs its worksheet on the dashboard; a filter card also needs the worksheet's filter |
| Move, resize or change one item | `modify_dashboard_item(item_id?, item_name?, x?, y?, w?, h?, text?, url?, font_size?, font_color?, background_color?)`: `item_id` or `item_name` |
| Remove any item | `remove_dashboard_item(item_id, …)` |
| Size | `modify_dashboard(size_type?, width?, height?, min_width?, max_width?, min_height?, max_height?)` |

`modify_workbook_format(worksheet_names?, dashboard_name?, …)` formats several worksheets and a dashboard at once.

### What has no tool yet

- **Data source:** adding or removing one in an existing workbook.
- **Filter:** sharing any filter but a list of values of one data source: ranges, relative dates, Top N and condition filters stay per worksheet.
- **Dashboard:** changing the click link of an image, or the background colour of worksheets, containers, filter cards and legends.
- **Action:** creating set actions. Existing ones are listed.
- **Set, parameter:** renaming one.
- **Colours:** changing the colour of one value.
- **Story:** creating one.

## Sources

- Two workbooks saved by Tableau 2026.3, and the sample workbooks that come with Tableau Public.
- A workbook made by hand in Tableau Public, for go-to-sheet actions, parameter actions and shared filters.
- The code of this server, which follows Tableau's published file format. Shared filters, sets, hierarchies, folders and actions come from there: the two workbooks don't use them.
- Tool names and inputs: the code of this server.
