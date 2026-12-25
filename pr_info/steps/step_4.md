# Step 4: Clean up `annotations.py`

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_4.md`). Remove the header
> lines of `src/tableau_local_mcp/tools/annotations.py` and fix all findings as listed below,
> keeping behaviour unchanged. Rerun the scratch probe from step 1; it must pass. Run the checks
> the project rules require, including pylint explicitly and mypy with `lxml-stubs`. Run the
> formatter and `tests/test_tool_snapshot.py`, then make exactly one commit containing only
> `annotations.py`.

## Precondition

`.scratch/test_probe_issue34.py` and `.scratch/issue34_baseline.json` exist (from step 1). If not,
write one line to `pr_info/.blocked.txt` and stop.

## WHERE

`src/tableau_local_mcp/tools/annotations.py`

## WHAT / HOW

- Delete the three header lines.
- Remove `from typing import Optional`. `Optional[X]` → `X | None` (×12).
- Add `from mcp.types import ToolAnnotations`. In `tableau_add_totals`, use
  `annotations=ToolAnnotations(title="Add Grand Totals", readOnlyHint=False)`.
- Model docstrings:
  - `AddReferenceLineInput`: `"""Input for adding a reference line to a worksheet."""`
  - `RemoveReferenceLineInput`: `"""Input for removing reference lines from a worksheet."""`
  - `AddAnnotationInput`: `"""Input for adding an annotation to a worksheet."""`
  - `RemoveAnnotationInput`: `"""Input for removing annotations from a worksheet."""`
- Tool docstrings, using the summary's template:
  - `tableau_add_reference_line`: "Add a reference line to a worksheet." / "Markdown confirmation, or a one-line error message."
  - `tableau_remove_reference_line`: "Remove reference lines from a worksheet." / "Markdown confirmation, or a one-line message when nothing was found or on error."
  - `tableau_add_annotation`: "Add an annotation to a worksheet." / "Markdown confirmation, or a one-line error message."
  - `tableau_remove_annotation`: "Remove annotations from a worksheet." / "Markdown confirmation, or a one-line message when nothing matched or on error."
- `DOC201`: append to the `tableau_add_totals` docstring. This text is client-visible:

  ```
      Returns:
          Markdown summary of the row and column totals, or a one-line error message.
  ```

- Delete the unused `role = field_col.get("role", "measure")` in `tableau_add_reference_line`. Keep
  ignoring `custom_value`.
- Guard `getparent()` in `tableau_remove_reference_line` without `assert`. Keep the count unchanged:

  ```python
  parent = rl.getparent()
  if parent is not None:
      parent.remove(rl)
  removed += 1
  ```

- `return f"No reference lines found to remove."` → plain string (`F541`, `W1309`).
- Leave the `AddTotalsInput` docstring and `_insert_in_table_order` unchanged.

## ALGORITHM

None.

## DATA

Return values unchanged.

## TESTS

- No test files change, and the test count stays unchanged.
- Run the probe: it passes. The calls equal the baseline (calls 10–14), and the dump-diff assertion passes (here the texts of steps 1–4).
- Run `tests/test_tool_snapshot.py` on its own.
- Slow or integration tests for this step: none.
