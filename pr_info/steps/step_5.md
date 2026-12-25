# Step 5 — Clean-up of `filters_worksheet.py`

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_5.md` exactly.
> Clean up `src/tableau_local_mcp/tools/filters_worksheet.py`. Produce exactly one commit, containing only that file.

## Precondition

- `.scratch/probe_36_before.json` and `.scratch/test_probe_36.py` exist. If not, write one line to `pr_info/.blocked.txt` and stop.

## WHERE

`src/tableau_local_mcp/tools/filters_worksheet.py`

## WHAT / HOW

- Delete the three header lines.
- Imports: drop `from typing import List, Optional`; add `from mcp.types import ToolAnnotations`.
- `Optional[X]` → `X | None` (7×). `List[str]` → `list[str]`.
- `tableau_add_worksheet_filter`:
  - `annotations=ToolAnnotations(title="Add a Filter to a Worksheet", readOnlyHint=False)`. Only these two values, as today.
  - Append to the existing docstring, which otherwise stays unchanged (client-visible):
    ```

    Returns:
        Markdown summary of the filter, or a one-line error message.
    ```
  - `desc = f"all values (quick filter)"` → a plain string.
  - `nsmap` stays: it is used.
- `tableau_remove_worksheet_filter`:
  - `return f"No matching filters found."` → a plain string.
  - Guard both `getparent()` calls; `removed += 1` stays outside the guard:
    ```python
    parent = filt.getparent()
    if parent is not None:
        parent.remove(filt)
    removed += 1
    ```
- `tableau_add_relative_date_filter`: delete the `if ds is None: return "Error: Cannot determine datasource."` branch. `_find_ws_datasource` raises instead of returning `None`. The unchecked `range_type` stays as it is.
- Model docstrings (client-visible, exact text):
  - `RemoveWorksheetFilterInput`: `"""Input for removing filters from a worksheet."""`
  - `AddRelativeDateFilterInput`: `"""Input for adding a relative date filter to a worksheet."""`
- Tool docstrings (`description=` stays unchanged):
  - `tableau_remove_worksheet_filter`:
    ```
    """Remove filters from a worksheet.

    Returns:
        Markdown confirmation, or a one-line message when nothing matched or on error.
    """
    ```
  - `tableau_add_relative_date_filter`:
    ```
    """Add a relative date filter to a worksheet.

    Returns:
        Markdown confirmation, or a one-line error message.
    """
    ```
- Fix any other finding without changing behaviour.

## ALGORITHM

```
for filt in ws.findall(".//filter"):
    if field_name given and it does not match the column: continue (unchanged logic)
    parent = filt.getparent()
    if parent is not None: parent.remove(filt)
    removed += 1
```

The two existing branches keep their structure; only the remove call is wrapped.

## DATA

The return values stay unchanged.

## TESTS

- Test files written or changed: none in `tests/`. Scratch probe: `.scratch/test_probe_36.py` (run with `env_vars={"PYTHONHASHSEED": "0"}`).
- Slow or integration tests: none.
- Checks: the project's checks, with pylint run explicitly (issue requirement). Then the probe: no `behaviour` diff, and the `tools` diff within `ALLOWED`. The `tableau_add_worksheet_filter` description now differs. Then `run_pytest_check` on the full suite, then `tests/test_tool_snapshot.py` on its own: both green. Then the formatter, then commit this file only.

Commit message: `refactor(tools): type and lint clean-up of filters_worksheet.py`
