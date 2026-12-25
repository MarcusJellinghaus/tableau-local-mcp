# Step 5: `tools/sets.py`

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_5.md`)
> of issue #24. Move the set tools from `src/tableau_local_mcp/server.py` to
> `src/tableau_local_mcp/tools/sets.py` with `move_symbol`, following the summary's
> move method. Point the tests at the new module, run the checks the summary names,
> and make exactly one commit.

## WHERE

- Create `src/tableau_local_mcp/tools/sets.py`
- Modify `src/tableau_local_mcp/server.py`, `tests/test_round_trips.py`

## WHAT

`symbol_names`, in this order:
```
AddSetInput, tableau_add_set,
tableau_list_sets,
RemoveSetInput, tableau_remove_set
```
- `async def tableau_add_set(params: AddSetInput) -> str`
- `async def tableau_list_sets(params: DatasourceSelector) -> str`
  (its model is core and stays in `models_common`)
- `async def tableau_remove_set(params: RemoveSetInput) -> str`

## HOW

- `tools/sets.py`: header lines (measured), a one-line module docstring, imports from
  core: `app.mcp`, `models_common.DatasourceSelector`, `state._workbook_cache`,
  `workbook_io._parse_workbook`, `xml_helpers._find_datasource`,
  `xml_helpers._insert_in_ds_order`. Never import `server`.
- `server.py`:
  - restore the final registration block:
    ```python
    from tableau_local_mcp.tools import (  # noqa: F401
        analysis_visuals,
        calc_fields,
        hyper,
        parameters,
        sets,
    )
    ```
  - remove the empty banners `# Tier 1: Sets (Create / List / Remove)` (with its
    `# ===` lines) and `# --- Tier 1: Parameters & Sets ---`.
  - remove only the imports the move made unused (none are expected).
  - trim header codes that no longer fire in `server.py`: re-run ruff, mypy and pylint
    on it with the candidate codes removed (the `# pylint: disable=` line included);
    remove only the codes that no longer fire.

## ALGORITHM

```
move_symbol(..., dry_run=True); verify bodies; git status
move_symbol(...)
add docstring + measured header to the new module
restore final registration block (5 topics); remove both banners; trim header
fix test imports
run required checks; format; commit
```

## DATA

No data structures change.

## TESTS

- After the real `move_symbol` (ALGORITHM line "fix test imports"), in the same commit,
  fixing what `move_symbol` wrote: in `tests/test_round_trips.py` (`CASES`, id `set`) switch
  `server.tableau_add_set` / `server.AddSetInput` to `sets.tableau_add_set` /
  `sets.AddSetInput`. Import `sets` from `tableau_local_mcp.tools` without an alias,
  together with `parameters`, on a line separate from the aliased
  `hyper as hyper_tools` line. Keep the `server` import.
- Final check: a fresh import of `tableau_local_mcp.server` lists 80 tools
  (`tests/test_server.py`, `tests/test_tool_snapshot.py`); the snapshot is unchanged.
- Regression guard: `tests/test_tool_snapshot.py` (run on its own) and the full test run.
- Slow / integration: none.

## Commit

`refactor(tableau_local_mcp): move set tools to tools/sets.py`
