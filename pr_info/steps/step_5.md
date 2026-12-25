# Step 5: Clean up `tooltips.py`, final verification

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_5.md`). Remove the header
> lines of `src/tableau_local_mcp/tools/tooltips.py` and fix all findings as listed below,
> keeping behaviour unchanged. Set `REQUIRE_ALL_TEXTS = True` in the scratch probe from step 1 and
> rerun it; it must pass, which asserts that the dump differs in exactly the twelve texts of the summary. Run the checks the project rules require,
> including pylint explicitly and mypy with `lxml-stubs`, and the full test suite. Run the
> formatter and `tests/test_tool_snapshot.py`, then make exactly one commit containing only
> `tooltips.py`. Delete the probe files afterwards.

## Precondition

`.scratch/test_probe_issue34.py` and `.scratch/issue34_baseline.json` exist (from step 1). If not,
write one line to `pr_info/.blocked.txt` and stop.

## WHERE

`src/tableau_local_mcp/tools/tooltips.py`. It has no pylint header; delete the two existing header lines.

## WHAT / HOW

- `from typing import List, Optional` → `from typing import Any`.
  - `Optional[str]` → `str | None`.
  - `List[dict]` → `list[dict[Any, Any]]` in `SetTooltipInput.tooltip_lines` and in `_build_tooltip_xml`.
  - Not `dict[str, Any]`: `str_strip_whitespace=True` would strip the keys.
- Signatures:

  ```python
  def _resolve_field_ref(simple_name: str, root: etree._Element) -> str:
  def _build_tooltip_xml(tooltip_lines: list[dict[Any, Any]], root: etree._Element) -> etree._Element:
  ```

- Add `from mcp.types import ToolAnnotations`. Replace both `annotations={...}` dicts with
  `ToolAnnotations(...)` using the same keys and values.
- Add the summary's `validate_filepath` docstring to both models. Leave the docstrings of
  `SetTooltipInput` and `ListTooltipsInput` unchanged.
- `Returns:` sections for the helpers (`DOC201` ×3):
  - `_extract_tooltip_text`: "The text of `elem` and all its descendants, tails included."
  - `_build_tooltip_xml`: "The new `<customized-tooltip>` element, not yet attached to a worksheet."
  - `_resolve_field_ref`: turn the existing prose "Returns the fully-qualified form with proper
    qualifiers like: …" with its four example lines into the `Returns:` section, placed last,
    after the "Qualifier key" text. Don't add a second description.
- `E741`: rename `l` → `line` in the four generator expressions of `tableau_set_tooltip`.
- Guard `getparent()` without `assert`. Keep `action` outside the `if`, because inside it pylint
  reports `E0606`:

  ```python
  parent = existing.getparent()
  if parent is not None:
      idx = list(parent).index(existing)
      parent.remove(existing)
      parent.insert(idx, new_tooltip)
  action = "Replaced existing"
  ```

- Leave `import re as _re` where it is, inside the loop.

## ALGORITHM (final verification)

```
set REQUIRE_ALL_TEXTS = True in .scratch/test_probe_issue34.py
run probe -> passes: calls equal baseline, every difference is an ALLOWED_DUMP_DIFF entry
             with exactly the expected text, and all twelve entries are present
probe fails -> fix the code, rerun
check the summary's "Client-visible text changes" table (pr_info/steps/summary.md) against
  .scratch/issue34_dump_diff.txt; the PR description later takes the old -> new list from that table
full test suite green, test count unchanged; file-size check passes
delete .scratch/test_probe_issue34.py, .scratch/issue34_baseline.json, .scratch/issue34_dump_diff.txt
```

## DATA

Return values unchanged. The input schema of `tableau_set_tooltip` is unchanged
(`dict[Any, Any]` and `dict` produce the same schema).

## TESTS

- No test files change, and the test count stays unchanged.
- Run the probe with `REQUIRE_ALL_TEXTS = True`: it passes. The calls equal the baseline (calls 15–18 cover both
  the replace and the add path), and the dump-diff assertion confirms exactly the twelve texts, all present.
- Run `tests/test_tool_snapshot.py` on its own, then the full test suite.
- Slow or integration tests for this step: none.
