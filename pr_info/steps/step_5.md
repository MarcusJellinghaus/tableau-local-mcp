# Step 5: Move the set-tooltip tool into `tools/tooltips.py`

## LLM prompt

> Read `pr_info/steps/summary.md` (especially "Move procedure") and this file, `pr_info/steps/step_5.md`. Implement step 5 only: move the set-tooltip tool and its helpers from `src/tableau_local_mcp/server.py` into the existing `src/tableau_local_mcp/tools/tooltips.py` with `move_symbol` (dry run first), apply the hand edits listed here, run the checks from the summary, and make exactly one commit. Code moves unchanged.

## Precondition

Each symbol under WHAT exists at module level in `server.py`. If one doesn't, write one line to `pr_info/.blocked.txt` and stop.

## WHERE

- Modify `src/tableau_local_mcp/tools/tooltips.py` (~160 → ~420 lines) and `src/tableau_local_mcp/server.py`.

## WHAT

`symbol_names`, in this order:

```
SetTooltipInput, _resolve_field_ref, _build_tooltip_xml, tableau_set_tooltip
```

Signatures are unchanged:
- `def _resolve_field_ref(simple_name: str, root) -> str`
- `def _build_tooltip_xml(tooltip_lines: List[dict], root) -> etree._Element`: the only caller of `_resolve_field_ref`
- `async def tableau_set_tooltip(params: SetTooltipInput) -> str`

The nested `_resolve_field_ref` inside `tools/worksheets_modify.py` stays untouched. It causes no stray import here.

## HOW

- `tooltips.py`:
  - Its existing header, docstring and code stay.
  - The new symbols land below the imports and above `ListTooltipsInput`. Keep that order; don't reorder.
  - `import re as _re` stays inside `_build_tooltip_xml`.
  - Replace its `# ruff: noqa` line by hand with the following. There is no pylint line:
    ```python
    # ruff: noqa: ANN001, D102, DOC201, E741, UP006, UP035, UP045
    ```
- Imports come only from the core modules, never from `server`.
- `server.py`:
  - Restore the full registration block from the summary, which lists all 18 topics. `tooltips` is already in it.
  - Remove `E741` from the `# ruff: noqa` header line.
  - Remove the banner `# --- Tool: Set Tooltip ---` if nothing is left under it.

## ALGORITHM

```
dry-run move_symbol -> verify bodies unchanged -> git status: tooltips.py modified? stop and report (don't delete or revert)
move_symbol for real
restore full registration block; drop E741; drop empty banner
extend tooltips.py "# ruff: noqa" line
format -> checks from summary -> commit
```

## DATA

No data or return-value changes.

## TESTS

- No test file changes: no test calls `tableau_set_tooltip` or its helpers.
- Guard: `tests/test_tool_snapshot.py` run on its own, then the full suite with the test count unchanged. The compact diff is the main proof of a pure move.
- Slow/integration tests: none.
