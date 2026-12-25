# Step 3: Move the theme tool to `tools/themes.py`

## LLM prompt

> Read `pr_info/steps/summary.md` (especially "Move procedure") and this file, `pr_info/steps/step_3.md`. Implement step 3 only: move the theme tool from `src/tableau_local_mcp/server.py` to the new `src/tableau_local_mcp/tools/themes.py` with `move_symbol` (dry run first), apply the hand edits listed here, run the checks from the summary, and make exactly one commit. Code moves unchanged.

## Precondition

Each symbol under WHAT exists at module level in `server.py`. If one doesn't, write one line to `pr_info/.blocked.txt` and stop.

## WHERE

- Create `src/tableau_local_mcp/tools/themes.py` (~300 lines).
- Modify `src/tableau_local_mcp/server.py`.

## WHAT

`symbol_names`, in this order:

```
ApplyThemeInput, tableau_apply_theme
```

Signature unchanged: `async def tableau_apply_theme(params: ApplyThemeInput) -> str`.

## HOW

- Header of `themes.py` (no pylint line), followed by the module docstring:
  ```python
  # mypy: ignore-errors
  # ruff: noqa: B023, DOC201, UP006, UP035, UP045
  """MCP tool that applies a formatting theme to a workbook."""
  ```
- Imports come only from the core modules, never from `server`.
- `server.py`:
  - Restore the full registration block, including `encodings` and `formatting`, and add `themes` between `sets` and `tooltips`.
  - Remove `B023` from the `# ruff: noqa` header line.
  - Remove the banner `# --- Tool: Apply Theme ---` if nothing is left under it.

## ALGORITHM

```
dry-run move_symbol -> verify bodies unchanged -> git status clean-up
move_symbol for real
restore registration block (+ themes); drop B023; drop empty banner
write themes.py header + docstring
format -> checks from summary -> commit
```

## DATA

No data or return-value changes.

## TESTS

- No test file changes: no test calls `tableau_apply_theme`.
- Guard: `tests/test_tool_snapshot.py` run on its own, then the full suite with the test count unchanged. The compact diff is the main proof of a pure move.
- Slow/integration tests: none.
