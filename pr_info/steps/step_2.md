# Step 2: Move formatting tools to `tools/formatting.py`

## LLM prompt

> Read `pr_info/steps/summary.md` (especially "Move procedure") and this file, `pr_info/steps/step_2.md`. Implement step 2 only: move the formatting tools from `src/tableau_local_mcp/server.py` to the new `src/tableau_local_mcp/tools/formatting.py` with `move_symbol` (dry run first), apply the hand edits listed here, update `tests/test_round_trips.py`, run the checks from the summary, and make exactly one commit. Code moves unchanged.

## Precondition

Each symbol under WHAT exists at module level in `server.py`. If one doesn't, write one line to `pr_info/.blocked.txt` and stop.

## WHERE

- Create `src/tableau_local_mcp/tools/formatting.py` (~400 lines).
- Modify `src/tableau_local_mcp/server.py` and `tests/test_round_trips.py`.

## WHAT

`symbol_names`, in this order:

```
FormatFieldInput, tableau_format_field,
SetAxisInput, tableau_set_axis,
SetWorksheetFormatInput, tableau_set_worksheet_format
```

Signatures stay as they are, e.g. `async def tableau_format_field(params: FormatFieldInput) -> str`.

## HOW

- Header of `formatting.py`, followed by the module docstring:
  ```python
  # mypy: ignore-errors
  # ruff: noqa: ANN001, ANN202, D101, D102, D103, F541, UP045
  # pylint: disable=f-string-without-interpolation
  """MCP tools that format fields, axes and worksheets."""
  ```
- Imports come only from the core modules, never from `server`.
- `server.py`:
  - Restore the full registration block, including `encodings` from step 1, and add `formatting` between `filters` and `hyper`.
  - No header code goes stale in this step.
  - Remove these banners if nothing is left under them:
    - `# Tool #45: Set Axis Properties`
    - `# Tool #46: Set Worksheet Format (font, background, borders)`
  - `FormatFieldInput` and `tableau_format_field` sit under Tier 2 banners that stay. Don't remove those.
- `tests/test_round_trips.py`:
  - The `format` case and `test_twbx_round_trip_keeps_hyper_extract` use `formatting.tableau_format_field` and `formatting.FormatFieldInput`.
  - Import with `from tableau_local_mcp.tools import encodings, formatting`, merged into the existing tools import line, with no alias. Undo any other import form `move_symbol` writes.

## ALGORITHM

```
dry-run move_symbol -> verify bodies unchanged -> git status clean-up
move_symbol for real
restore registration block (+ formatting); drop empty banners
write formatting.py header + docstring
fix test_round_trips.py references
format -> checks from summary -> commit
```

## DATA

No data or return-value changes.

## TESTS

- Change: `tests/test_round_trips.py` (`format` case and `test_twbx_round_trip_keeps_hyper_extract` references only).
- Guard: `tests/test_tool_snapshot.py` run on its own, then the full suite with the test count unchanged.
- Slow/integration tests: none. The twbx round trip uses the Hyper extract fixture already in the default run.
