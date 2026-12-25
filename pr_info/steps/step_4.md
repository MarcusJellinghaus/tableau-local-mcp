# Step 4: Move reference line, annotation and totals tools to `tools/annotations.py`

## LLM prompt

> Read `pr_info/steps/summary.md` (especially "Move procedure") and this file, `pr_info/steps/step_4.md`. Implement step 4 only: move the reference line, annotation and totals tools from `src/tableau_local_mcp/server.py` to the new `src/tableau_local_mcp/tools/annotations.py` with `move_symbol` (dry run first). Delete the stray `server` import before running any test, apply the hand edits listed here, run the checks from the summary, and make exactly one commit. Code moves unchanged.

## Precondition

Each symbol under WHAT exists at module level in `server.py`. If one doesn't, write one line to `pr_info/.blocked.txt` and stop.

## WHERE

- Create `src/tableau_local_mcp/tools/annotations.py` (~410 lines).
- Modify `src/tableau_local_mcp/server.py`.

## WHAT

`symbol_names`, in this order:

```
AddReferenceLineInput, tableau_add_reference_line,
RemoveReferenceLineInput, tableau_remove_reference_line,
AddAnnotationInput, tableau_add_annotation,
RemoveAnnotationInput, tableau_remove_annotation,
AddTotalsInput, _TABLE_ELEMENT_ORDER, _insert_in_table_order, tableau_add_totals
```

- Signatures are unchanged, e.g. `async def tableau_add_totals(params: AddTotalsInput) -> str`.
- Helper: `_insert_in_table_order(table: etree._Element, tag: str) -> etree._Element`, which uses `_TABLE_ELEMENT_ORDER`. `tableau_add_totals` is its only caller.

## HOW

- **First hand edit, before any test:** delete the stray line `from tableau_local_mcp.server import _TABLE_ELEMENT_ORDER` that `move_symbol` writes into `annotations.py`. Left in place, it makes the server import circular. Plain `run_ruff_check` reports it as `F811`. Don't suppress `F811`.
- Header of `annotations.py`, followed by the module docstring:
  ```python
  # mypy: ignore-errors
  # ruff: noqa: D101, D103, DOC201, F541, F841, UP045
  # pylint: disable=f-string-without-interpolation,unused-variable
  """MCP tools that add and remove reference lines and annotations and add totals."""
  ```
- Imports come only from the core modules, never from `server`.
- `server.py`:
  - Restore the full registration block, including `encodings`, `formatting` and `themes`, and add `annotations` between `analysis_visuals` and `calc_fields`.
  - No header code goes stale in this step.
  - Remove these banners if nothing is left under them:
    - `# --- Tool: Add Totals ---`
    - `# Tool #44: Add Reference Line`
    - `# Tool #49: Remove Reference Line`
    - `# Tool #68: Add Annotation`
    - `# Tool #76: Remove Annotation`

## ALGORITHM

```
dry-run move_symbol -> verify bodies unchanged -> git status clean-up
move_symbol for real
delete stray "from tableau_local_mcp.server import _TABLE_ELEMENT_ORDER"
restore registration block (+ annotations); drop empty banners
write annotations.py header + docstring
format -> checks from summary (plain ruff shows no F811) -> commit
```

## DATA

`_TABLE_ELEMENT_ORDER` stays a module-level `list[str]`, unchanged. No return-value changes.

## TESTS

- No test file changes: no test calls these tools.
- Guard: `tests/test_tool_snapshot.py` run on its own, then the full suite with the test count unchanged. The compact diff is the main proof of a pure move.
- Slow/integration tests: none.
