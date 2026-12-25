# Summary — Issue #23: Split 1, core modules

Move the shared core out of `src/tableau_local_mcp/server.py` into six flat modules, so the tool modules of the later splits (#24–#29) can import it. Pure move: moved code is byte-identical. Rules: epic #9 and `.claude/knowledge_base/refactoring_principles.md`.

## Architectural / design changes

Before: everything lives in `server.py` (FastMCP instance, models, caches, helpers, 80 tools, `main()`).

After: the shared core sits in modules beside `server.py`; the tools, the other models and `main()` stay in `server.py`.

| Module | Holds |
|---|---|
| `app.py` | `mcp = FastMCP("tableau_local_mcp")` |
| `state.py` | `_workbook_cache`, `_workbook_disk_state`, `_hyper_extract_cache`, `_hyper_extract_mtime_cache` |
| `workbook_io.py` | `_resolve_twb_path`, `_mtime_ns`, `_tree_hash`, `_forget_workbook`, `_parse_workbook` |
| `hyper_engine.py` | `_hyper_log_dir`, `_get_hyper_process`, `_resolve_hyper_path` |
| `xml_helpers.py` | `_find_datasource`, `_sanitize_field_name`, `_DS_ELEMENT_ORDER`, `_insert_in_ds_order`, `_PREFIX_TO_DERIVATION`, `_resolve_field_full`, `_find_ws_datasource`, `_find_column_in_ds` |
| `models_common.py` | `ReadWorkbookInput`, `DatasourceSelector` |

Import direction, one-way:

```
server ──► app, state, workbook_io, hyper_engine, xml_helpers, models_common
hyper_engine ──► workbook_io ──► state
```

- Nothing imports from `server`. Nothing is re-exported from `server`.
- Tools keep `@mcp.tool(...)` unchanged; `server.py` imports `mcp` from `app`. Tools register only when `server` is imported, so tests that count or snapshot tools still import `server`. Importing only `app` gives 0 tools.
- Caches are shared by import and cleared in place with `.clear()`, never rebound.
- `_hyper_log_dir` stays a `global` inside `hyper_engine`; never import it by name.
- The save logic stays inside `tableau_save_workbook`; `server.py` keeps importing `_workbook_cache`, `_workbook_disk_state`, `_mtime_ns`, `_forget_workbook`.

## Files

Created (all under `src/tableau_local_mcp/`):

- `app.py`, `state.py`, `workbook_io.py`, `hyper_engine.py`, `xml_helpers.py`, `models_common.py`

Modified:

- `src/tableau_local_mcp/server.py`: blocks removed, imports added/removed, header codes trimmed
- `tests/conftest.py`, `tests/test_server.py`, `tests/test_mcp_client.py`, `tests/test_tool_snapshot.py`: module prefixes only
- `docs/architecture/architecture.md`: short layout update (step 6)

Unchanged: `tests/test_round_trips.py`, `README.md`, `pyproject.toml`, `.large-files-allowlist`.

## Shared rules for every step

**Allowed edits only.** Besides the moved blocks: imports, the module docstring, header lines, test module prefixes, removing comments left empty, the architecture doc (step 6). Anything else is a code change. If a moved block needs one to work, write one line to `pr_info/.blocked.txt` and stop.

**Moving.** Cut whole top-level statements by hand, in their source order, with the comments directly above them. Don't use rope's `move_symbol`: it rewrites references inside moved code.

**New module layout**, top to bottom:

```
# mypy: ignore-errors              (only if mypy errors fire in this module)
# ruff: noqa: <codes>              (only codes that fire; wrap like server.py's header)
# pylint: disable=<codes>          (only codes that fire)
"""One-line module docstring."""

<stdlib imports>
<third-party imports>
<from tableau_local_mcp.<module> import ...>

<moved blocks>
```

**Header measurement (ruff).**

- New module: before writing its header, run the normal `run_ruff_check(target_directories=["src", "tests"], max_issues=30)` (no `--ignore-noqa`). `server.py` and `tests` are clean under their existing suppressions, so every code reported belongs to the new module. Write its `# ruff: noqa:` line from exactly those codes.
- `server.py`: run `run_ruff_check(target_directories=["src"], extra_args=["--ignore-noqa"], max_issues=30)` and remove any header code no longer listed for `server.py`. Use this run only for trimming `server.py`'s header.

**F401 gate (`server.py`).** Run `run_ruff_check(select=["F401"], extra_args=["--ignore-noqa"], target_directories=["src"])` and base the check on this run, not on the broad report above (its `max_issues` can cut rows). The `F401` rows for `server.py` must be exactly `json` and `SqlType` (already unused today, they stay). Remove any other import this step made unused.

Measure mypy and pylint the same way: run them on `src` and use only the codes reported for the new module. Also run the normal ruff check with `extra_args=["--extend-select", "RUF100"]`; it must be clean.

**Test style.** `from tableau_local_mcp import app, hyper_engine, models_common, server, state`, each file only the modules it uses. Change only the module prefix at each reference. Before the commit, search `tests/` for `server\.` followed by any name moved so far: none may remain.

**Done criteria per step (issue #23):**

- 31 tests collected, all green
- a fresh import of `tableau_local_mcp.server` lists 80 tools (`test_list_tools`, the tool count test in `test_server.py`)
- tool snapshot unchanged: `tests/tool_snapshot.json` not modified, `UPDATE_TOOL_SNAPSHOT` not set
- `run_ruff_check`, `run_mypy_check` and `run_pylint_check` pass over both `src` and `tests` (default targets). This is separate from the header measurement: it catches strict mypy rejecting `server.<name>` in tests for names `server.py` only imports
- `check_file_size(max_lines=600)` passes for the new modules
- compact diff (`git diff` via MCP): moved lines byte-identical; only allowed edits otherwise
- formatter run before the commit; one commit per step

**Tests.** The steps are pure moves, so TDD means: change the test prefixes first (they then fail, because the new module or name doesn't exist yet), then move the code until they pass. Steps 3 and 5 change no tests; the existing suite is their guard. Slow or integration test groups: none are defined. The Hyper tests in `tests/test_server.py` and `tests/test_round_trips.py` start a local Hyper process through `_get_hyper_process`; no external service.
