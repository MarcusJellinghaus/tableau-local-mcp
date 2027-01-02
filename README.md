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

The workbook tools work on both `.twb` (plain XML) and `.twbx` (packaged ZIP) files. Exceptions: `create_workbook` creates only `.twbx` files, and the extract tools (`list_extract_tables`, `describe_extract_table`, `query_extract`) take `.hyper` and `.twbx` files and refuse a `.twb`.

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

---

## Usage Examples

Once configured, you can interact with Tableau workbooks through natural language in Claude:

### Explore a workbook
> "Describe the workbook Superstore.twbx in my project folder"

### Add a calculated field
> "Add a Profit Margin calculated field using the formula SUM([Profit]) / SUM([Sales]) to the Superstore workbook"

### Create a visualization
> "Create a new worksheet called 'Sales Trend'. Put Order Date on Columns with one point per month and year, and Sales on Rows. Change mark type to Line."

### Build a dashboard
> "Create a dashboard named 'Overview'. Add the 'Sales Trend' and 'Regional Profit' worksheets side-by-side using horizontal container."

### Batch modifications
> "Add a Region Groups group that maps states to Northeast, Southeast, West Coast, and Midwest — then add a Sales bin at $500 intervals — then format Profit as currency — then save"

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

## Tools Overview

69 tools, plus `query_extract` with `--allow-sql-queries`, to read a workbook, build sheets and dashboards, manage fields, filters and actions, and save. [Tool list](docs/tools.md): the categories and every tool with what it does.

---

## Options

### SQL queries on extracts

`query_extract` is off by default. Add `--allow-sql-queries` to turn it on:

```json
"args": ["--project-dir", "<folder with your workbooks>", "--allow-sql-queries"]
```

With the flag, a query must be one SELECT or WITH statement. A query that contains the word `external` or a `U&` escape is refused. Hyper itself also blocks files outside the folder of the query's temporary copy. The SQL check is not a complete sandbox: leave the flag off unless you need SQL.

With the flag on, you can ask for example:

> "How many orders are there per category? Query the Hyper extract in Superstore.twbx"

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
├── docs/               # Architecture notes, tool list (tools.md), scope page (scope.md), workbook structure (workbook-structure.md), quality loop (quality-loop.md)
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
