# Step 2: Clean up `formatting.py`

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_2.md`). Remove the header
> lines of `src/tableau_local_mcp/tools/formatting.py` and fix all findings as listed below,
> keeping behaviour unchanged. Rerun the scratch probe from step 1; it must pass. Run the checks
> the project rules require, including pylint explicitly and mypy with `lxml-stubs`. Run the
> formatter and `tests/test_tool_snapshot.py`, then make exactly one commit containing only
> `formatting.py`.

## Precondition

`.scratch/test_probe_issue34.py` and `.scratch/issue34_baseline.json` exist (from step 1). If not,
write one line to `pr_info/.blocked.txt` and stop: the baseline can't be rebuilt from changed code.

## WHERE

`src/tableau_local_mcp/tools/formatting.py`

## WHAT / HOW

- Delete the three header lines.
- Remove `from typing import Optional`. `Optional[X]` → `X | None` (×20).
- Add `from mcp.types import ToolAnnotations`. In `tableau_format_field`, replace `annotations={...}`
  with `ToolAnnotations(title="Format a Field", readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=False)`.
- `FormatFieldInput.validate_filepath`: add the summary's `validate_filepath` docstring. Leave the
  `FormatFieldInput` docstring as it is.
- Model docstrings:
  - `SetAxisInput`: `"""Input for changing a worksheet's axes."""`
  - `SetWorksheetFormatInput`: `"""Input for formatting a worksheet."""`
- Tool docstrings, using the summary's template:
  - `tableau_set_axis`: "Change a worksheet's axes." / "Markdown list of the changes, or a one-line message when nothing changed or on error."
  - `tableau_set_worksheet_format`: "Format a worksheet." / "Markdown list of the changes, or a one-line message when nothing changed or on error."
- Nested helpers: add types only and keep the bodies, including `str(value)`:

  ```python
  def set_format(rule: etree._Element, attr: str, value: str) -> None:
  def get_or_create_rule(element_name: str) -> etree._Element:
  def set_fmt(rule: etree._Element, attr: str, value: str) -> None:
  ```

  Every caller already passes a string.
- Drop the `f` prefix of the placeholder-free `"**Important:** …"` parts in `tableau_set_axis` and
  `tableau_set_worksheet_format` (`F541` ×2, `W1309` ×2).
- Leave `if field_col:` in `tableau_set_axis` as it is.

## ALGORITHM

None: annotations and docstrings only.

## DATA

Return values unchanged.

## TESTS

- No test files change, and the test count stays unchanged.
- The existing `tableau_format_field` round-trip test stays green.
- Run the probe: it passes. The calls equal the baseline, and the dump-diff assertion passes (each difference is an `ALLOWED_DUMP_DIFF` entry with exactly the expected text; here the model docstrings of steps 1–2).
- Run `tests/test_tool_snapshot.py` on its own.
- Slow or integration tests for this step: none.
