# Step 4: `tools/parameters.py`

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_4.md`)
> of issue #24. Move the parameter tools from `src/tableau_local_mcp/server.py` to
> `src/tableau_local_mcp/tools/parameters.py` with `move_symbol`, following the
> summary's move method. Point the tests at the new module, run the checks the summary
> names, and make exactly one commit.

## WHERE

- Create `src/tableau_local_mcp/tools/parameters.py`
- Modify `src/tableau_local_mcp/server.py`, `tests/test_round_trips.py`

## WHAT

`symbol_names`, in this order:
```
tableau_list_parameters,
_next_parameter_name, _format_param_value,
AddParameterInput, tableau_add_parameter,
RemoveParameterInput, tableau_remove_parameter,
ModifyParameterInput, tableau_modify_parameter
```
- `async def tableau_list_parameters(params: ReadWorkbookInput) -> str`
  (its model is core and stays in `models_common`)
- `def _next_parameter_name(params_ds: etree._Element) -> str`
- `def _format_param_value(value: str, datatype: str) -> str`
- `async def tableau_add_parameter(params: AddParameterInput) -> str`
- `async def tableau_remove_parameter(params: RemoveParameterInput) -> str`
- `async def tableau_modify_parameter(params: ModifyParameterInput) -> str`

## HOW

- `tools/parameters.py`: header lines (measured; `SIM102` expected), a one-line module
  docstring, imports: `re`, `os`, `lxml.etree`, `pydantic`, and from core `app.mcp`,
  `models_common.ReadWorkbookInput`, `state._workbook_cache`,
  `workbook_io._parse_workbook`. Never import `server`.
- `server.py`:
  - restore the registration block with `analysis_visuals`, `calc_fields`, `hyper`, `parameters`.
  - remove the now-unused `import re`.
  - remove the empty banner `# Tier 1: Parameters (Create / Remove / Modify)` (with its
    `# ===` lines). Keep `# --- Tier 1: Parameters & Sets ---`: the set models still sit
    under it until step 5.
  - header: drop `SIM102`, and any other code that no longer fires: re-run ruff, mypy
    and pylint on `server.py` with the candidate codes removed (the
    `# pylint: disable=` line included); remove only the codes that no longer fire.

## ALGORITHM

```
move_symbol(..., dry_run=True); verify bodies; git status
move_symbol(...)
add docstring + measured header to the new module
restore registration block (4 topics); drop `re`; remove banner; trim header
fix test imports
run required checks; format; commit
```

## DATA

No data structures change.

## TESTS

- After the real `move_symbol` (ALGORITHM line "fix test imports"), in the same commit,
  fixing what `move_symbol` wrote: in `tests/test_round_trips.py` (`CASES`, id `parameter`) switch
  `server.tableau_add_parameter` / `server.AddParameterInput` to
  `parameters.tableau_add_parameter` / `parameters.AddParameterInput`. Import
  `parameters` from `tableau_local_mcp.tools` without an alias, on a line separate from
  the aliased `hyper as hyper_tools` line; let the formatter order the lines. Keep the
  `server` import.
- Regression guard: `tests/test_tool_snapshot.py` (run on its own) and the full test run.
- Slow / integration: none.

## Commit

`refactor(tableau_local_mcp): move parameter tools to tools/parameters.py`
