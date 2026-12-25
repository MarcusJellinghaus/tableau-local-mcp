# Architecture

`/implementation_review` checks changes against this file.

An MCP server (stdio) that lets an AI assistant read, modify and query Tableau workbooks on the local
disk. Everything is in `src/tableau_local_mcp/server.py`: the `FastMCP` instance, pydantic input models, caches, helpers and
80 tools.

## Data flow

- A tool call parses the workbook into an `lxml` tree and caches it in `_workbook_cache`.
- Modifying tools change the tree in memory only.
- `tableau_save_workbook` writes it to disk, after a `.bak` backup by default. For a `.twbx` (a ZIP) it
  rebuilds the archive and copies all other entries unchanged.
- Hyper tools run SQL on `.hyper` extracts through the Tableau Hyper API, a local process.

## Rules

- Every tool is `async`, takes one pydantic model, is named `tableau_<verb>_<object>` and sets the MCP
  annotations truthfully.
- Tools return text. Errors are returned as `Error ...` text, not raised.
- Only `tableau_save_workbook` writes a user's workbook.
- Children of a datasource follow Tableau's element order: insert through `_insert_in_ds_order`.
- Nothing is printed to stdout: it carries the MCP protocol.
