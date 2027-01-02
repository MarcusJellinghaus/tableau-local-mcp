# Tableau Local MCP Server

This server lets an AI assistant design Tableau dashboards the way a person does in Tableau: create sheets and charts, add calculated fields, arrange dashboards, and connect them with filters and actions. It works on local workbook files, explains what is in them, and protects them with checks and backups. It looks at the data as far as the design needs it, for example to see which values a filter offers.

It is a [Model Context Protocol (MCP)](https://modelcontextprotocol.io/) server for `.twb` and `.twbx` files. What belongs in it: [Scope](docs/scope.md). How a workbook is built, and which tool changes which part: [Workbook structure](docs/workbook-structure.md).

![Python](https://img.shields.io/badge/Python-3.11+-blue?logo=python&logoColor=white)
![MCP](https://img.shields.io/badge/MCP-1.0+-green)
![License](https://img.shields.io/badge/License-MIT-yellow)
![Tools](https://img.shields.io/badge/Tools-69%20(%2B1%20opt--in)-purple)

---

## What It Does

You can ask Claude to:

- **Inspect** workbook structure, fields, calculated fields, parameters, sets, worksheets, and dashboards.
- **Create** worksheets, dashboards, calculated fields, parameters, sets, groups, bins, aliases, and folders.
- **Modify** connections, parameter values, field formatting, mark properties, dashboard layouts, and filters.
- **Save** atomically, with automatic backup creation.
- **Query** (optional) embedded Hyper extract data using SQL, when the server is started with `--allow-sql-queries`.

All 69 tools, plus `query_extract` with `--allow-sql-queries`, work on both `.twb` (plain XML) and `.twbx` (packaged ZIP) formats, except `create_workbook`, which creates only `.twbx` files.

---

## Tools Overview

This MCP Server provides an extensive set of 69 tools, plus `query_extract` with `--allow-sql-queries`, categorized by their function:

| Category | Description |
|----------|-------------|
| **Structure & Metadata** | Read workbook structure, list fields, describe worksheets and dashboards. |
| **Calculated Fields** | Add, list, modify, and remove calculated fields with Tableau formulas. |
| **Parameters** | Add, modify, list, and remove workbook parameters (range/list/all). |
| **Sets, Groups & Bins** | Create manual/Top N sets, custom dimension groups, and numeric bin fields. |
| **Formatting & Organization** | Set number/date formats, add aliases, organize folders, hide fields. |
| **Worksheets & Dashboards** | Create, rename, duplicate, modify, and remove sheets/dashboards. |
| **Mark Properties & Axes** | Manage shelves, rows/cols, reference lines, annotations, tooltip texts, axes ranges. |
| **Filters & Actions** | Add/remove datasource, worksheet, or dashboard filters and interactive actions. |
| **Hyper Data Query** | List tables and describe schema data types of extracts; run SQL against them with `--allow-sql-queries`. |

<details>
<summary><strong>Full Tool List (69 tools, plus <code>query_extract</code> with <code>--allow-sql-queries</code>)</strong></summary>

### Metadata & Inspection Tools
- `describe_workbook`: An overview of the workbook: the Tableau release, each datasource with its connections and extract, the files in a `.twbx`, one line per dashboard or story (title, size, sheets, filter cards, actions), one line per worksheet (shelves, marks, mark properties, filters; hidden, and the datasource when there are several), and the number of fields, calculated fields and parameters. With `sheet_name`, a worksheet's details with fields in short form, reference line ids, shared filters, the fit of its own tab, the dashboards and stories that show it and its calculated fields, or a dashboard's items with ids, positions and the fit of each sheet there, and its actions.
- `read_xml`: Show the XML of one part of a workbook (a worksheet, dashboard or story, datasource or other top-level element), or find plain text in it with `search`, with secrets hidden; a long result is cut and `first_line` continues it.
- `list_fields`: List a datasource's field names, grouped by role and data type, with bins, groups, a count per number format and the hierarchies; `field_name` shows each matching field's internal name, role, type, format, its hierarchy and, for a calculated field, bin or group, its formula or source field.
- `list_field_dependencies`: List every place a field, parameter or set is used, also through formulas; an unknown name is an error.
- `list_tooltips`: One line with how many worksheets use the default tooltip, plus the names of those with a custom tooltip or no view; with `worksheet_name`, that sheet's tooltip text and Viz in Tooltip sheets.

### Calculated Fields & Parameters
- `add_calculated_field`: Add a calculated field, also a table calculation (running total, rank, moving average, percent of total); `compute_using` names the fields it computes along.
- `modify_calculated_field`: Change the formula, data type or `compute_using` of an existing calculated field; its name, other settings and uses stay.
- `remove_calculated_field`: Remove a calculated field from a datasource.
- `list_parameters`: One line per parameter (type, current value, range or number of list values); with `parameter_name`, the internal name and every list value of the matching parameters.
- `add_parameter`: Add a new parameter to a Tableau workbook.
- `modify_parameter`: Modify an existing parameter's value, range, or allowed values.
- `remove_parameter`: Remove a parameter from a Tableau workbook, with its parameter controls on dashboards. Any other use still refuses.

### Sets, Groups, and Bins
- `list_sets`: One line per set (manual with its member count, Top N, bin); with `set_name`, every member of the matching sets.
- `add_set`: Add a set to a datasource in a Tableau workbook.
- `modify_set`: Change the members or Top N settings of an existing set in place.
- `remove_set`: Remove a set from a datasource.
- `add_group`: Add a custom group to a datasource (combines dimension values into named groups).
- `add_bin`: Add a bin field to a datasource (groups numeric values into ranges).
- `modify_group`: Rename or remove the labels of a group, and move or remove its members; filters, colours, sorts and sets follow the labels.

### Organization & Formatting
- `modify_field_format`: Set the number or date format on a field in a datasource.
- `add_alias`: Add, change or remove aliases (display names for values) of a field; existing aliases are kept.
- `modify_folder`: Set the fields of a folder in a datasource; fields leave their old folder, hierarchies stay.
- `modify_hierarchy`: Create, change or remove a hierarchy (drill path) of dimensions; fields leave their folder or old hierarchy.
- `modify_field`: Rename a field and set its description, hidden flag, default aggregation, role, geographic role and bin size.

### Filters & Actions
- `list_filters`: One line per worksheet and datasource filter with its number of values; with `worksheet_name`, that sheet's filters and those of its datasources with every value.
- `add_data_source_filter`: Add a pre-filter at the datasource level.
- `remove_data_source_filter`: Remove a datasource-level filter.
- `add_worksheet_filter`: Add a categorical or quantitative filter to a worksheet; a range on a measure filters the total per mark or single rows (`apply_to`). A categorical filter can be shared by several worksheets (`shared_worksheet_names`).
- `add_relative_date_filter`: Add a relative date filter to a worksheet.
- `remove_worksheet_filter`: Remove a filter from a worksheet.
- `list_actions`: One line per action: type, activation, source and target sheets, what it sets, field mappings or a highlight's fields, URL and clearing.
- `add_action`: Add a filter, highlight, URL, go-to-sheet or change-parameter action to a dashboard; a highlight can light up only chosen fields.
- `remove_action`: Remove an action from the workbook by name.

### Worksheets & Mark Properties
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

### Design, Axes & Annotations
- `modify_axis`: Configure axis properties: title, range, gridlines, etc.
- `add_reference_line`: Add reference lines to continuous axes.
- `remove_reference_line`: Remove a reference line from a worksheet.
- `add_annotation`: Add a text note to a worksheet, placed at the Rows and Columns values you give.
- `remove_annotation`: Remove annotations from a worksheet.
- `modify_tooltip`: Set or replace customized tooltip text on a worksheet.
- `modify_worksheet_format`: Format worksheet fonts, shading, lines.
- `modify_workbook_format`: Apply a visual theme across worksheets and a dashboard.
- `modify_legend`: Show or hide a legend on the sheet. A legend on a dashboard comes from `add_dashboard_item`.

### Dashboards & Layouts
- `create_dashboard`: Create a new dashboard.
- `remove_dashboard`: Remove a dashboard with its window, device layouts, preview image and the actions that name it.
- `modify_dashboard`: Change a dashboard's name, title or size. Only the inputs given change. A new name is applied to its window, preview image and actions. An empty `title` deletes the own title. `size_type` is `fixed`, `automatic` or `range`; left out, `width`/`height` mean fixed and a `min_*`/`max_*` input means range, which keeps the bounds left out.
- `remove_dashboard_item`: Remove one item from a dashboard by its id. A container goes with what is inside. Removing a sheet's last zone also removes its legends and filter cards. To move a sheet, add the new place first, then remove the old one.
- `add_dashboard_item`: Add one item to a dashboard, chosen by `item_type`: a worksheet, text, title, blank, image, web page, horizontal or vertical container, filter card, parameter control or a sheet's legend (`mark_property` `color`, `size`, `shape`). Each type takes only its own inputs; others are refused. A filter card or legend needs its worksheet on the dashboard. `container_id` puts the item at the end of a horizontal/vertical container, sized only by a given `w`/`h` along it; without it, it lies on top of the layout at `x`/`y`/`w`/`h`, with a default size per type. A worksheet is also registered in the dashboard's window and keeps a hidden title hidden.
- `modify_dashboard_layout`: Replace a dashboard's whole layout with a `layout` tree of nodes, named like the item types of `add_dashboard_item`; a layout without any item is refused. Children of a container share it evenly; a child's `size` changes that: `'200px'` stays fixed, `'20%'` is converted to pixels, children without a size take the rest. Only the root takes `x`/`y`/`w`/`h`. In a column, a text, title, filter, parameter control or legend without a size keeps its own height, and so does an inner container without a worksheet beside them; an unsized `blank` takes only the room that is left. A filter or legend node needs its worksheet in the same tree. A `title` node (at most one) shows the stored title, else the dashboard's name; a `parameter` node (`parameter_name`) shows a parameter control; a `legend` node (`worksheet_name`, `mark_property` `color`, `size` or `shape`) shows that sheet's legend, and in a row takes a pixel size such as `'160px'`. Example, a 200 px filter column beside two charts of equal width: `{'type': 'horizontal_container', 'children': [{'type': 'filter', 'worksheet_name': 'Sales', 'field_name': 'Region', 'size': '200px'}, {'type': 'worksheet', 'worksheet_name': 'Sales'}, {'type': 'worksheet', 'worksheet_name': 'Profit'}]}`
- `modify_dashboard_item`: Move, resize and change the text, link or colour of one item of a dashboard, by `item_id` or `item_name`. Inputs left out stay as they are; `modify_dashboard_layout` replaces the whole layout.

### Connection & Save Tools
- `modify_connection`: Modify the connection details of a datasource.
- `modify_data_source`: Rename a datasource (its caption) and update the references to it in sheets, dashboards and actions.
- `list_custom_sql`: List the Custom SQL queries, and whether there is Initial SQL.
- `check_workbook`: Check a workbook for damage, its unsaved edits included: one line per problem with the tool that fixes it, problems from the edits apart from those already in the file.
- `save_workbook`: Save a modified workbook back to disk, or discard its unsaved edits (`discard_edits`).
- `create_workbook`: Create a new `.twbx` from one CSV file, with one datasource and an empty sheet; written at once, never over an existing file. It also writes an extract with the CSV's rows, which Tableau Public needs; numbers are stored as real, so ids of 17 or more digits lose precision.

### Hyper Data Query Tools
- `list_extract_tables`: One line per table of a .hyper extract, as `"Extract"."Extract": 5 columns, 1,000 rows`; a .twbx with several extracts gets one heading per extract.
- `describe_extract_table`: One line per column of a table, as `Amount: DOUBLE, nullable`, then the first 3 rows with cells separated by ` | `; cells longer than 40 characters are cut and marked with `…`. With `field_name`, the values of one field instead: 20 at a time, most rows first (`page` for more, `search` for values containing a text), or the smallest and largest value of a date or number field; stored values from the whole extract, filters not applied.
- `query_extract`: Run a SQL query against a Tableau Hyper extract file. The reply is a header line and one line per row, cells separated by ` | `, numbers unrounded; cells longer than 50 characters are cut and marked with `…`. Registered only with `--allow-sql-queries`.

</details>

---

## Prerequisites

- **Python 3.11+**
- **Tableau Hyper API** — requires a compatible OS (macOS, Windows, or Linux x86_64)
- **Claude Desktop** (or any MCP-compatible client)

---

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/MarcusJellinghaus/tableau-local-mcp.git
cd tableau-local-mcp
```

### 2. Create a virtual environment (recommended)

```bash
python3 -m venv venv
source venv/bin/activate  # macOS/Linux
# or: venv\Scripts\activate  # Windows
```

### 3. Install the server

```bash
pip install . "mcp-coder-utils @ git+https://github.com/MarcusJellinghaus/mcp-coder-utils.git"
```

Name `mcp-coder-utils` with its GitHub URL in the same command: without it, pip takes the older copy from PyPI.

After updating the checkout, run `pip install . "mcp-coder-utils @ git+https://github.com/MarcusJellinghaus/mcp-coder-utils.git"` again: the command runs an installed copy.

For development (tests), install with `pip install ".[dev]" "mcp-coder-utils @ git+https://github.com/MarcusJellinghaus/mcp-coder-utils.git"`.

### 4. Verify installation

```bash
tableau-local-mcp --project-dir <folder>
# Should start the MCP server via stdio (will wait for input from an MCP client)
```

`python -m tableau_local_mcp --project-dir <folder>` starts the same server.

To run from the checkout instead, use `pip install -e . "mcp-coder-utils @ git+https://github.com/MarcusJellinghaus/mcp-coder-utils.git"`, then `python -m tableau_local_mcp --project-dir <folder>`.

---

## Configuration

### Claude Desktop

Add the server to your Claude Desktop configuration file:

**macOS**: `~/Library/Application Support/Claude/claude_desktop_config.json`  
**Windows**: `%APPDATA%\Claude\claude_desktop_config.json`

```json
{
  "mcpServers": {
    "tableau": {
      "command": "tableau-local-mcp",
      "args": ["--project-dir", "<folder with your workbooks>"],
      "env": {}
    }
  }
}
```

The server opens and writes files only inside the `--project-dir` folder; the one exception is the log file from `--log-file` (see [Logging](#logging)). The `check`, `describe` and `fingerprint` commands read any path you give them, and `fingerprint strip` also writes it (see [Check workbooks from the command line](#check-workbooks-from-the-command-line), [Describe a workbook from the command line](#describe-a-workbook-from-the-command-line) and [Remove Tableau's fingerprint](#remove-tableaus-fingerprint)). `--project-dir` is required: an existing client configuration without it stops working until you add it.

> **Tip**: Claude Desktop doesn't see an activated virtual environment, so point `command` to the full, absolute path of the command. On macOS/Linux:
> ```json
> "command": "/absolute/path/to/tableau-local-mcp/venv/bin/tableau-local-mcp"
> ```
> On Windows (backslashes doubled because it is JSON):
> ```json
> "command": "C:\\path\\to\\tableau-local-mcp\\venv\\Scripts\\tableau-local-mcp.exe"
> ```

After saving, **restart Claude Desktop** to pick up the new server.

### SQL queries on extracts

`query_extract` is off by default. Add `--allow-sql-queries` to turn it on:

```json
"args": ["--project-dir", "<folder with your workbooks>", "--allow-sql-queries"]
```

With the flag, a query must be one SELECT or WITH statement. A query that contains the word `external` or a `U&` escape is refused. Hyper itself also blocks files outside the folder of the query's temporary copy. The SQL check is not a complete sandbox: leave the flag off unless you need SQL.

### Logging

`--log-level` sets how much is logged: `DEBUG`, `INFO`, `WARNING`, `ERROR` or `CRITICAL`. The default is `INFO`; lower case works too.

By default the log is plain text on stderr and no file is written. `--log-file <path>` writes the log as JSON lines to that file instead; nothing then goes to stderr. The file is appended to and never rotated. A relative path counts from the current folder, not from `--project-dir`, and the file may lie outside `--project-dir`.

```json
"args": ["--project-dir", "<folder with your workbooks>", "--log-level", "DEBUG", "--log-file", "<path to log file>"]
```

The log never holds the parameters of a well-formed tool call, at any level: they can contain SQL, usernames, server names and formulas. Every tool call gets one log line with the tool name, duration, outcome and exception type, never its parameters or error message; a failed call reaches the client as an error (`isError`). Known limits:

- The `mcp` library logs the content of malformed requests: `arguments` that are not an object at WARNING, a line that is not valid JSON at ERROR.
- Hyper writes its own `hyperd.log` in its temp folder; it can contain SQL.

---

## Check workbooks from the command line

`tableau-local-mcp check <files>` checks saved `.twb` and `.twbx` files without starting the server, e.g. in CI. It finds what the MCP tool `check_workbook` finds and needs no `--project-dir`:

```bash
tableau-local-mcp check Sales.twbx Reports/Overview.twb
```

It prints one line per finding to stdout, with the path as given, the severity and, where a tool repairs it, that tool:

```
Sales.twbx: problem: field 'Margin': uses unknown field [Gone] → modify_calculated_field
Sales.twbx: warning: datasource 'demo': file demo.csv is not in the package
```

Exit codes:

- `0`: no findings, or warnings only.
- `1`: at least one problem, a damaged zip or XML included.
- `2`: a usage error, or a file that is missing, a folder, not a `.twb`/`.twbx`, or can't be opened (one line on stderr). The other files are still checked.

A clean result doesn't prove that Tableau opens the file.

## Describe a workbook from the command line

`tableau-local-mcp describe <file>` writes the full description of a saved `.twb` or `.twbx` as Markdown to stdout, without starting the server and without `--project-dir`. Commit its output next to the workbook, and a pull request shows the design changes in readable form:

```bash
tableau-local-mcp describe Sales.twbx > Sales.md
```

```
# Sales.twbx

Saved by Tableau 2026.1.0, file format 18.1

## Datasource demo
- connection: textscan demo.csv
- extract: on

### Fields
- Amount: measure, real, format "#,##0.00"
- Profit Ratio: calculated measure, real
```

One item per line, never cut, in a stable order: what has an order in the workbook (the values of a parameter list) keeps it, set members are sorted by value, everything else by name. So the same workbook gives the same text, and one new field adds only a few lines. Formulas and Custom SQL are code blocks. Connection secrets and the text of an Initial SQL are never written. The output is UTF-8 with LF line ends on every OS.

Exit codes:

- `0`: the description is written.
- `2`: a usage error, or a file that is missing, a folder, not a `.twb`/`.twbx`, or damaged (one line on stderr, nothing on stdout).

---

## Remove Tableau's fingerprint

Tableau writes a device and author fingerprint into every workbook it saves: IDs of the machine, author, license and site as attributes of the root `<workbook>` element, plus a `WorkbookFingerprinting` entry in its format manifest. It adds them again on every save in Tableau.

`tableau-local-mcp fingerprint check <files>` names them; `tableau-local-mcp fingerprint strip <files>` removes them in place. Both print names only, never the ID values, and need no `--project-dir`:

```
$ tableau-local-mcp fingerprint check Sales.twbx
Sales.twbx: _.fcp.WorkbookFingerprinting.true...author-id
Sales.twbx: _.fcp.WorkbookFingerprinting.true...machine-id
Sales.twbx: WorkbookFingerprinting
$ tableau-local-mcp fingerprint strip Sales.twbx
Sales.twbx: removed 3 fingerprint entries
```

Exit codes:

- `check`: `0` no fingerprint, `1` a fingerprint found.
- `strip`: `0` done.
- Both: `2` for a usage error, or a file that is missing, a folder, not a `.twb`/`.twbx`, can't be read or can't be written (read-only included), with one line on stderr. The other files are still handled. Unlike `check`, a damaged zip or XML exits `2` here, not `1`.

`strip` writes the file atomically and makes no `.bak`: a backup would keep the IDs. A file without a fingerprint is not written.

`save_workbook` removes the fingerprint on every save that writes and says so in its reply. A save without edits writes nothing, so a fingerprint stays: use `fingerprint strip` for it.

Don't run `fingerprint strip` on a workbook that a running server holds with unsaved edits: the file changes on disk, so the server refuses the next save and discards those edits.

---

## Usage Examples

Once configured, you can interact with Tableau workbooks through natural language in Claude:

### Explore a workbook
> "Read the structure of my Superstore workbook at ~/Documents/My Tableau Repository/Workbooks/Superstore.twbx"

### Add a calculated field
> "Add a Profit Margin calculated field using the formula [Profit] / [Sales] to the Superstore workbook"

### Create a visualization
> "Create a new worksheet called 'Sales Trend'. Add Order Date (Month) to Columns and Sales to Rows. Change mark type to Line."

### Build a dashboard
> "Create a dashboard named 'Overview'. Add the 'Sales Trend' and 'Regional Profit' worksheets side-by-side using horizontal container."

### Batch modifications
> "Add a Region Groups group that maps states to Northeast, Southeast, West Coast, and Midwest — then add a Sales bin at $500 intervals — then format Profit as currency — then save"

### Query extract data (optional)
> "How many orders are there per category? Query the Hyper extract in Superstore.twbx"

Needs a server started with `--allow-sql-queries`.

---

## How It Works

```
Claude Desktop ←→ MCP Protocol (stdio) ←→ src/tableau_local_mcp/
                                          (server.py entry point, tools/ modules)
                                                         │
                                               ┌─────────┼─────────┐
                                               │         │         │
                                             lxml    Hyper API   Python
                                               │         │       stdlib
                                         .twb/.twbx   .hyper    zipfile
                                         XML editing  SQL query  archive
                                                      (opt-in)
```

- **XML Modification**: Uses `lxml` to parse and modify Tableau's XML structure inside `.twb` files. Handles the specific XML schema requirements for each element type.
- **TWBX Support**: Reads the `.twb` straight from the `.twbx` ZIP archive, without extracting it. On save only the `.twb` entry is replaced; every entry keeps its order, timestamp, compression and attributes.
- **Hyper Queries**: Uses the official Tableau Hyper API to list and describe tables in embedded `.hyper` extract files and, with `--allow-sql-queries`, to run SQL queries against them.
- **Backup Safety**: A save writes a complete temp file next to the workbook and replaces the workbook with it, so the file is either the old or the new version. A timestamped `.bak` is made first, and an existing backup is never overwritten. A save with nothing changed since the read writes nothing and makes no backup.

---

## Important Notes

- **Save workflow**: All modification tools operate in memory. Call `save_workbook` to persist changes to disk. If a save fails, the file on disk is unchanged and the edits stay in memory, so the save can be repeated. The one exception: if the workbook was changed or removed on disk since it was read, the save is refused and the edits are discarded. To throw the edits away on purpose, call `save_workbook` with `discard_edits: true`: the file is not touched, and the next tool call reads it again. The one tool that writes without `save_workbook` is `create_workbook`, which only creates new files.
- **Datasource auto-selection**: If a workbook has only one datasource, it's automatically selected. Otherwise, the tool prompts you to specify which one.
- **Paths inside the project folder**: Workbook and extract paths must lie inside the `--project-dir` folder. Relative paths count from it; `..` and links leading outside it are refused. The `check`, `describe` and `fingerprint` commands read any path you give them; `fingerprint strip` also writes it.
- **Close the workbook in Tableau first**: Before Claude edits a workbook, close it in Tableau. Tableau doesn't see the saved changes, and its own save would overwrite them.
- **Backup by default**: `save_workbook` creates a `.bak` backup before the workbook is replaced. If the replace fails, that backup is deleted again. Disable with `create_backup: false`. No backup is made when nothing changed, because nothing is written.
- **Windows: workbook open elsewhere**: A save can fail while another program has the workbook open, depending on how that program opens the file. The edits stay in memory: close the program and save again.
- **Windows: file permissions**: Permissions set on a single workbook are reset on save to the ones inherited from its folder.
- **Preview images**: previews show the state of the last save in Tableau, including data removed since.

---

## Project Structure

```
tableau-local-mcp/
├── src/tableau_local_mcp/
│   ├── __init__.py        # Package marker
│   ├── __main__.py        # Entry point: runs a command (check, describe, fingerprint) or the server
│   ├── server.py          # Server: registers the tools, runs over stdio
│   ├── app.py             # FastMCP instance the tools register on
│   ├── state.py           # Server context: project folder and caches
│   ├── workbook_io.py     # Locate, parse and cache workbooks
│   ├── twb_writer.py      # Writes workbook XML in Tableau's style
│   ├── hyper_engine.py    # Hyper process and .hyper extract paths
│   ├── xml_helpers.py     # Shared XML lookups
│   ├── models_common.py   # Input models and path types shared by several tools
│   ├── fingerprints.py    # Finds and removes Tableau's fingerprint in a workbook tree
│   ├── fingerprint_command.py  # The fingerprint check / strip command
│   ├── checks/            # Workbook checker: the check tool, the check command, the tests
│   ├── describe/          # Readers of a workbook's design, the describe command
│   └── tools/             # 69 tools (+ query_extract with --allow-sql-queries), one module per topic
├── tests/              # pytest suite
├── tools/              # read_github_deps.py: GitHub install specs for CI
├── docs/               # Architecture notes, scope page (scope.md), workbook structure (workbook-structure.md), quality loop (quality-loop.md)
├── pyproject.toml      # Package metadata and dependencies
├── README.md           # This file
├── LICENSE             # MIT License
└── .gitignore          # Python/OS gitignore
```

---

## Tech Stack

- **Python 3.11+** — server runtime
- **[MCP SDK](https://github.com/modelcontextprotocol/python-sdk)** (`mcp`) — Model Context Protocol framework
- **[lxml](https://lxml.de/)** — fast XML parsing and manipulation
- **[Tableau Hyper API](https://help.tableau.com/current/api/hyper_api/en-us/index.html)** — reads and writes `.hyper` extract files; SQL queries on them with `--allow-sql-queries`
- **[Pydantic](https://docs.pydantic.dev/)** — input validation and schema definitions

---

## Contributing

Contributions are welcome! Please:

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/my-feature`)
3. Commit your changes (`git commit -m 'Add my feature'`)
4. Push to the branch (`git push origin feature/my-feature`)
5. Open a Pull Request

How changes are checked in Tableau itself: [Quality loop](docs/quality-loop.md).

---

## License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.

Exception: the Tableau workbook schemas in `src/tableau_local_mcp/schemas/tableau/` are © Salesforce, Inc., under the Apache License 2.0 — see [their source and license](src/tableau_local_mcp/schemas/README.md).

---

## Acknowledgments

- [Anthropic](https://www.anthropic.com/) for Claude and the MCP protocol
- [Tableau](https://www.tableau.com/) for the Hyper API
- Built with assistance from Claude
