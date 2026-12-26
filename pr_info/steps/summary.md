# Summary — #71: `tableau_query_hyper` off by default, block SQL that reaches other files

Part of epic #12 (Phase 2: Safety). Read the issue's Constraints before any step: they hold
measured facts (regex, Hyper settings, test pitfalls) that the steps rely on.

## Goal

SQL runs only when the user starts the server with `--allow-sql-queries`. When it is on, the known
ways to reach other files are blocked twice:

1. **Text rules** (`_check_sql` in `tools/hyper.py`): a query is refused before Hyper starts if
   - its first keyword after whitespace and comments is not SELECT or WITH,
   - it contains the whole word `external` (ignore case), or
   - it contains a Unicode escape: `u&` (ignore case) directly followed by `"` or `'`.
2. **Hyper itself**: the query's Hyper process starts with `external_file_blacklist="*"` and
   `database_dir_whitelist=<temp folder of the query copy>`.

Without the flag the server has 79 tools; with it, 80.

## Architectural / design changes

- **Opt-in registration.** Every tool still registers on import, except `tableau_query_hyper`: it
  has no `@mcp.tool` decorator. `enable_query_tool()` in `tools/hyper.py` sets
  `context.allow_sql_queries = True` and calls `mcp.add_tool(...)` with the name and annotations
  the decorator used to set. `main()` calls it when `--allow-sql-queries` is given, so anything that
  imports the server without `main()` gets the tool off. Tests call the same function.
- **New context field.** `ServerContext.allow_sql_queries: bool = False` in `state.py`. `clear()`
  keeps it, like `project_dir`. `tableau_list_hyper_tables` and `tableau_describe_hyper_table` read
  it to name `tableau_query_hyper` in their replies only when it is enabled.
- **Hyper settings per call.** `_get_hyper_process(parameters=None)` in `hyper_engine.py` merges
  optional settings with `log_dir`. Only `tableau_query_hyper` passes settings; other callers are
  unchanged. A failed start is turned into Error text by the tool's existing `except`, and the
  query runs inside that same `with`, so it never runs without the settings.
- **Query check first.** `tableau_query_hyper` checks the string it executes
  (`params.sql.strip().rstrip(";")`) before the path check, and returns
  `Error: query refused: <rule>`.
- **Test isolation.** The autouse `fresh_context` fixture resets the field and removes
  `tableau_query_hyper` if a test registered it; tests enable SQL with one call to
  `hyper.enable_query_tool()`. No extra fixture.
- **Minimum Hyper API** raised to `tableauhyperapi>=0.0.27579` (the settings are undocumented; an
  unknown setting stops Hyper from starting; this is the measured version).
- Import layers are unchanged: `tools/hyper.py` already may import `state` and `app`.

## Files created or modified

| File | Change | Step |
|---|---|---|
| `src/tableau_local_mcp/tools/hyper.py` | `_check_sql`, docstring and `sql` description | 1 |
| `tests/tools/test_hyper.py` (new) | text-rule tests | 1 |
| `tests/test_server.py` | `WITH ... DELETE` in the two does-not-change tests | 1 |
| `tests/test_project_dir.py` | `EXTRA_ARGS` gets `sql` for `tableau_query_hyper` | 1 |
| `src/tableau_local_mcp/hyper_engine.py` | `_get_hyper_process(parameters=None)` | 2 |
| `src/tableau_local_mcp/tools/hyper.py` | query starts Hyper with the two settings | 2 |
| `pyproject.toml` | `tableauhyperapi>=0.0.27579` | 2 |
| `tests/tools/test_hyper.py` | engine-layer tests, 100,000-row sort | 2 |
| `src/tableau_local_mcp/state.py` | field `allow_sql_queries` | 3 |
| `src/tableau_local_mcp/tools/hyper.py` | drop decorator, `enable_query_tool()`, conditional hints | 3 |
| `src/tableau_local_mcp/server.py` | `--allow-sql-queries` | 3 |
| `tests/conftest.py` | `fresh_context` resets the field and removes the tool | 3 |
| `tests/test_server.py`, `tests/test_mcp_client.py` | tool count 79 / 80; `main()` with the flag | 3 |
| `tests/test_tool_snapshot.py` | with and without the flag | 3 |
| `tests/test_project_dir.py` | all-tools test enables SQL | 3 |
| `tests/tools/test_hyper.py` | reply hints with and without the flag | 3 |
| `README.md` | tool count, flag, "not a complete sandbox" | 4 |
| `docs/architecture/architecture.md` | registration, tool count, `state.py`, data flow | 4 |

`tests/tool_snapshot.json` keeps its 80 entries and does not change.

## Steps

1. Text rules for `tableau_query_hyper`.
2. Hyper's own file-access settings for `tableau_query_hyper`.
3. `tableau_query_hyper` registered only with `--allow-sql-queries`.
4. README and architecture document.
