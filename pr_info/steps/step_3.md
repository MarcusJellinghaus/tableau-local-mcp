# Step 3: Clean up `themes.py`

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_3.md`). Remove the header
> lines of `src/tableau_local_mcp/tools/themes.py` and fix all findings as listed below, keeping
> behaviour unchanged. Rerun the scratch probe from step 1; it must pass. Run the checks the
> project rules require, including pylint explicitly and mypy with `lxml-stubs`. Run the
> formatter and `tests/test_tool_snapshot.py`, then make exactly one commit containing only
> `themes.py`.

## Precondition

`.scratch/test_probe_issue34.py` and `.scratch/issue34_baseline.json` exist (from step 1). If not,
write one line to `pr_info/.blocked.txt` and stop.

## WHERE

`src/tableau_local_mcp/tools/themes.py`. It has no pylint header; delete the two existing header lines.

## WHAT / HOW

- Remove `from typing import List, Optional`. `Optional[X]` → `X | None` (×12) and
  `Optional[List[str]]` → `list[str] | None`.
- Add `from mcp.types import ToolAnnotations`. Use
  `annotations=ToolAnnotations(title="Apply Corporate Theme", readOnlyHint=False)`.
- `B023`: bind the loop variable in the nested helper. Keep the body:

  ```python
  def _get_rule(element: str, style: etree._Element = style) -> etree._Element:
  ```

- `DOC201`: append to the `tableau_apply_theme` docstring. This text is client-visible:

  ```
      Returns:
          Markdown summary of the applied theme, or a one-line error message.
  ```

- Leave the `ApplyThemeInput` docstring as it is. Don't fix that the tool purges colours before
  answering "No theme properties were provided.", or that it ignores an unknown dashboard name.

## ALGORITHM

None.

## DATA

Return values unchanged.

## TESTS

- No test files change, and the test count stays unchanged.
- Run the probe: it passes. The calls equal the baseline (call 9 exercises `_get_rule` on two worksheets), and the
  dump-diff assertion passes (here the texts of steps 1–3).
- Run `tests/test_tool_snapshot.py` on its own.
- Slow or integration tests for this step: none.
