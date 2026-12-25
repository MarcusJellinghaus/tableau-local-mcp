# Step 3: `tools/calc_fields.py`

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_3.md`)
> of issue #24. Move the calculated-field tools from `src/tableau_local_mcp/server.py`
> to `src/tableau_local_mcp/tools/calc_fields.py` with `move_symbol`, following the
> summary's move method. Point the tests at the new module, run the checks the summary
> names, and make exactly one commit.

## WHERE

- Create `src/tableau_local_mcp/tools/calc_fields.py`
- Modify `src/tableau_local_mcp/server.py`, `tests/test_server.py`

## WHAT

`symbol_names`, in this order:
```
tableau_list_calculated_fields,
AddCalculatedFieldInput, tableau_add_calculated_field,
RemoveCalculatedFieldInput, tableau_remove_calculated_field
```
- `async def tableau_list_calculated_fields(params: DatasourceSelector) -> str`
  (its model is core and stays in `models_common`)
- `async def tableau_add_calculated_field(params: AddCalculatedFieldInput) -> str`
- `async def tableau_remove_calculated_field(params: RemoveCalculatedFieldInput) -> str`

## HOW

- The tools sit between `tableau_list_fields`, `tableau_list_parameters` and
  `tableau_modify_connection`, and the models sit under `# Input Models (Pydantic v2)`.
  Check in the dry run that the neighbours stay untouched. Both banners stay.
- `tools/calc_fields.py`: header lines (measured), a one-line module docstring,
  imports from core: `app.mcp`, `models_common.DatasourceSelector`,
  `state._workbook_cache`, `workbook_io._parse_workbook`,
  `xml_helpers._find_datasource`, `xml_helpers._sanitize_field_name`
  (`_sanitize_field_name` stays in `xml_helpers`). Never import `server`.
- `server.py`:
  - restore the registration block with `analysis_visuals`, `calc_fields`, `hyper`.
  - remove the now-unused `_sanitize_field_name` from the `xml_helpers` import.
  - trim header codes that no longer fire in `server.py`: re-run ruff, mypy and pylint
    on it with the candidate codes removed (the `# pylint: disable=` line included);
    remove only the codes that no longer fire.

## ALGORITHM

```
move_symbol(..., dry_run=True); verify bodies and untouched neighbours; git status
move_symbol(...)
add docstring + measured header to the new module
restore registration block (3 topics); drop _sanitize_field_name import; trim header
fix test imports
run required checks; format; commit
```

## DATA

No data structures change.

## TESTS

- After the real `move_symbol` (ALGORITHM line "fix test imports"), in the same commit,
  fixing what `move_symbol` wrote: in `tests/test_server.py` (`_add_double`) switch
  `server.tableau_add_calculated_field` / `server.AddCalculatedFieldInput` to
  `calc_fields.tableau_add_calculated_field` / `calc_fields.AddCalculatedFieldInput`.
  Add `from tableau_local_mcp.tools import calc_fields` on its own line, separate from the
  aliased `hyper as hyper_tools` line (ruff I001):
  ```python
  from tableau_local_mcp.tools import calc_fields
  from tableau_local_mcp.tools import hyper as hyper_tools
  ```
  Keep the `server` import.
- Regression guard: `tests/test_tool_snapshot.py` (run on its own) and the full test run.
- Slow / integration: none.

## Commit

`refactor(tableau_local_mcp): move calculated-field tools to tools/calc_fields.py`
