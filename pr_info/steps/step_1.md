# Step 1: `tools` package, `tools/hyper.py`, architecture doc

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_1.md`)
> of issue #24. Create the `tools` package and move the Hyper tools from
> `src/tableau_local_mcp/server.py` to `src/tableau_local_mcp/tools/hyper.py` with
> `move_symbol`, following the summary's move method. Point the tests at the new module,
> update the architecture doc, run the checks the summary names, and make exactly one commit.

## WHERE

- Create `src/tableau_local_mcp/tools/__init__.py`, `src/tableau_local_mcp/tools/hyper.py`
- Modify `src/tableau_local_mcp/server.py`, `tests/test_server.py`, `tests/test_round_trips.py`,
  `docs/architecture/architecture.md`

## WHAT

`symbol_names`, in this order:
```
HyperFileInput, tableau_list_hyper_tables,
HyperTableInput, tableau_describe_hyper_table,
HyperQueryInput, tableau_query_hyper,
_extract_column_names_from_sql
```
Signatures stay as they are, e.g. `async def tableau_query_hyper(params: HyperQueryInput) -> str`.

## HOW

- `tools/__init__.py`: `move_symbol` creates it empty. Replace its content with
  exactly one line: `"""MCP tools, one module per topic."""` (ruff D104).
- `tools/hyper.py`: header lines (only codes that fire; `S608` and `SIM117` are
  expected), then a one-line module docstring, then imports. Core names come from
  `tableau_local_mcp.app` (`mcp`) and `tableau_local_mcp.hyper_engine`
  (`_get_hyper_process`, `_resolve_hyper_path`); `Connection`, `TableName` from
  `tableauhyperapi`. Never import `server`.
- `server.py`:
  - add the registration block after the core imports:
    ```python
    from tableau_local_mcp.tools import (  # noqa: F401
        hyper,
    )
    ```
    The formatter may collapse it to one line; keep whatever it writes.
  - remove the now-unused imports `itertools`, `Connection`, `TableName`,
    `_get_hyper_process`, `_resolve_hyper_path`. `json` and `SqlType` stay unless
    `move_symbol` drops them.
  - remove the empty banner `# Hyper Data Query Tools` (with its `# ===` lines).
  - header: drop `S608` and `SIM117`; drop `F401` only if `json` and `SqlType` are both gone.
- `docs/architecture/architecture.md`: short update of the layout paragraph, worded
  to stay true through split 6:
  - `tools/<topic>.py` holds the tools moved so far, one module per topic.
    `server.py` holds the remaining tools, their models and helpers, and `main()`.
  - A tool registers when its module is imported; `server.py` imports all tool modules.
  - Imports run `server` → `tools` → core modules. Tool modules don't import
    `server` or each other.

## ALGORITHM

```
move_symbol(server.py, symbols, tools/hyper.py, dry_run=True); verify bodies; git status
move_symbol(server.py, symbols, tools/hyper.py)
write __init__.py docstring; add hyper.py docstring + measured header
restore registration block (hyper); remove banner + unused imports; trim server header
fix test imports; update architecture.md
run required checks; format; commit
```

## DATA

No data structures change. Tools return the same text.

## TESTS

- After the real `move_symbol` (ALGORITHM line "fix test imports"), in the same commit:
  switch the test references to the new module, fixing what `move_symbol` wrote.
  - `tests/test_server.py`: `server.tableau_query_hyper` / `server.HyperQueryInput`
    → `hyper_tools.tableau_query_hyper` / `hyper_tools.HyperQueryInput` (in `_query`
    and the test near line 183).
  - `tests/test_round_trips.py`: the same in `test_twbx_round_trip_keeps_hyper_extract`.
  - Both files add their own import line, alias needed because local variables named
    `hyper` would hide the module:
    `from tableau_local_mcp.tools import hyper as hyper_tools`.
    Both keep `from tableau_local_mcp import ... server ...`.
  - If `move_symbol` writes the import without the alias, adjust it by hand.
- Regression guard: `tests/test_tool_snapshot.py` (run on its own) and the full test run.
- Slow / integration: none registered. `tests/test_server.py` and `tests/test_round_trips.py`
  start the local Hyper process through `hyper_engine`; they run in the normal test run.

## Commit

`refactor(tableau_local_mcp): move Hyper tools to tools/hyper.py`
