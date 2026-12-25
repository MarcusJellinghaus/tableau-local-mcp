# Step 7 — Clean-up of `sorts.py`

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_7.md` exactly.
> Clean up `src/tableau_local_mcp/tools/sorts.py`. Produce exactly one commit, containing only that file.

## Precondition

- `.scratch/probe_36_before.json` and `.scratch/test_probe_36.py` exist. If not, write one line to `pr_info/.blocked.txt` and stop.

## WHERE

`src/tableau_local_mcp/tools/sorts.py`

## WHAT / HOW

- Delete the three header lines.
- Drop `from typing import List, Optional`. `Optional[X]` → `X | None` (4×). `List[str]` → `list[str]`.
- `tableau_add_sort`:
  - Delete the unused `nsmap = {...}` line; it has no side effect.
  - `return f"Error: Worksheet has no view element."` → a plain string.
- `tableau_remove_sort`: guard both `getparent()` calls; `removed += 1` stays outside the guard:
  ```python
  parent = sort_el.getparent()
  if parent is not None:
      parent.remove(sort_el)
  removed += 1
  ```
- Model docstrings (client-visible, exact text):
  - `AddSortInput`: `"""Input for adding a sort to a worksheet."""`
  - `RemoveSortInput`: `"""Input for removing sorts from a worksheet."""`
- Tool docstrings (`description=` stays unchanged):
  - `tableau_add_sort`:
    ```
    """Add a sort to a worksheet.

    Returns:
        Markdown confirmation, or a one-line error message.
    """
    ```
  - `tableau_remove_sort`:
    ```
    """Remove sorts from a worksheet.

    Returns:
        Markdown confirmation, or a one-line message when nothing matched or on error.
    """
    ```
- The set-based pick in `_find_ws_datasource` stays unchanged. Fix any other finding without changing behaviour.

## ALGORITHM

```
for sort_el in ws.findall(".//sort"):
    if field_name given and it does not match the column: skip (unchanged logic)
    parent = sort_el.getparent()
    if parent is not None: parent.remove(sort_el)
    removed += 1
```

## DATA

The return values stay unchanged.

## TESTS

- Test files written or changed: none in `tests/`. Scratch probe: `.scratch/test_probe_36.py` (run with `env_vars={"PYTHONHASHSEED": "0"}`); it covers all three sort types and sheet `Two`.
- Slow or integration tests: none.
- Checks: the project's checks, with pylint run explicitly (issue requirement). Then the probe: no `behaviour` diff, and the `tools` diff within `ALLOWED`. Then `run_pytest_check` on the full suite, then `tests/test_tool_snapshot.py` on its own: both green. Then the formatter, then commit this file only.

Commit message: `refactor(tools): type and lint clean-up of sorts.py`
