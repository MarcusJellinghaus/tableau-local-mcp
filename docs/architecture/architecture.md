# Architecture

`/implementation_review` checks changes against this file.

An MCP server (stdio) that lets an AI assistant read, modify and query Tableau workbooks on the local
disk.

The server has 80 tools. All of them live in `src/tableau_local_mcp/tools/<topic>.py`, one module
per topic, each with its input models and the helpers only it uses.
`src/tableau_local_mcp/server.py` holds only the registration import and `main()`.

A tool registers on the `FastMCP` instance when its module is imported; `server.py` imports all
tool modules. The shared core sits in flat modules beside `server.py`:

- `app.py`: the `FastMCP` instance the tools register on
- `state.py`: the caches, cleared in place, never rebound
- `workbook_io.py`: locate, parse and cache workbooks
- `hyper_engine.py`: the Hyper process and `.hyper` extract paths
- `xml_helpers.py`: shared XML lookups, the field matcher `_ref_matches_field`, `_insert_in_ds_order`
  and `_insert_after_last`
- `models_common.py`: input models shared by several tools

`schemas/` holds Tableau's published XSD files for the `.twb` format; only the tests use them so far
(source, license and limits: `schemas/README.md`).

Imports run one way: `server` → `tools` → core modules, `hyper_engine` → `workbook_io` → `state`.
Tool modules don't import `server` or each other. No core module imports `server` or `tools`.
import-linter enforces these rules (`.importlinter`).

## Data flow

- A tool call parses the workbook into an `lxml` tree and caches it in `_workbook_cache`.
- Modifying tools change a deep copy of the cached tree and store it in `_workbook_cache` only on
  success, so a call that fails or changes nothing leaves the cached workbook as it was. Nothing is
  written to disk.
- `tableau_save_workbook` writes it to disk, after a `.bak` backup by default; the output keeps the
  workbook's extension. For a `.twbx` (a ZIP) it rebuilds the archive from the source workbook, replaces
  the `.twb` entry it read and copies all other entries unchanged.
- Hyper tools run SQL on `.hyper` extracts through the Tableau Hyper API, a local process.

## Rules

- Every tool is `async`, takes one pydantic model, is named `tableau_<verb>_<object>` and sets the MCP
  annotations truthfully.
- Tools return text. Errors are returned as `Error ...` text, not raised.
- Only `tableau_save_workbook` writes a user's workbook.
- Children of a datasource follow Tableau's element order: insert through `_insert_in_ds_order`.
- Filters and sorts in a worksheet's `<view>` go in through `_insert_after_last(view, elem, _VIEW_PRECEDING)`.
- Nothing is printed to stdout: it carries the MCP protocol.
