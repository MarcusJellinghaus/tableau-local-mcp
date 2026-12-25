# Step 3: Clean up `filters.py`, then remove the probe

## LLM prompt

> Read `pr_info/steps/summary.md` and this file, then implement step 3 only.
> If `.scratch/test_probe_32.py` is missing, create it from the summary. Run the
> probe before editing: it writes the baseline if missing, or confirms it. Make the
> changes below, re-run the probe and the checks listed in the summary's "Per-step
> checks", then commit only `src/tableau_local_mcp/tools/filters.py`. Finally,
> delete the probe and baseline files.

## WHERE

- `src/tableau_local_mcp/tools/filters.py`

## WHAT

- `ListFiltersInput.worksheet_name: str | None`: the type spelling changes; the
  default and `Field` stay the same.
- `ListFiltersInput.validate_filepath(cls, v: str) -> str`: docstring only.
- `_parse_filter_element(filt: etree._Element) -> dict[str, str]`: the return type,
  the type of `info`, the docstring and the `except` branch change.
- `tableau_list_filters(params: ListFiltersInput) -> str`: decorator only.

## HOW

1. **Test first.** Run the probe before any edit. If a baseline exists and the probe
   fails, write one line to `pr_info/.blocked.txt` and stop.
2. Delete the two header lines `# mypy: ignore-errors` and
   `# ruff: noqa: D102, DOC201, UP045`.
3. UP045: change `Optional[str]` to `str | None` and remove `from typing import Optional`.
4. Add `from mcp.types import ToolAnnotations`. Change the decorator to
   `ToolAnnotations(title="List All Filters", readOnlyHint=True,
   destructiveHint=False, idempotentHint=True, openWorldHint=False)`.
5. Add the shared `validate_filepath` docstring from the summary.
6. `_parse_filter_element`:
   - Change the signature to `-> dict[str, str]` and the variable to
     `info: dict[str, str] = {...}`.
   - DOC201: extend the docstring as shown under ALGORITHM. It's a private helper,
     so this text isn't sent to clients.
   - Change `elif ig.get("member"): excluded.append(ig.get("member"))` to
     `elif member := ig.get("member"): excluded.append(member)`. The truthiness
     check stays.
7. Re-run the probe, then run the per-step checks.
8. **Finish.**
   - Confirm that no file under `tests/` changed against `origin/main`, so the test
     count is unchanged.
   - Delete `.scratch/test_probe_32.py` and `.scratch/probe_32_baseline.json` with
     `delete_this_file`.

If the probe fails after the change and only a behaviour change would fix it,
write one line to `pr_info/.blocked.txt` and stop.

## ALGORITHM

```python
def _parse_filter_element(filt: etree._Element) -> dict[str, str]:
    """Parse a <filter> element into a readable dict.

    Returns:
        The filter's column, class and Markdown details.
    """
    ...
            for ig in inner:
                if ig.get("function") == "union":
                    ...  # unchanged
                elif member := ig.get("member"):
                    excluded.append(member)
```

## DATA

`_parse_filter_element` returns `{"column": str, "class": str, "details": str}`, as
before. The input schema of `ListFiltersInput` is unchanged: `str | None` and
`Optional[str]` produce the same JSON schema, and the probe's dump confirms this.

## TESTS

- No new or changed committed tests; the test count is unchanged.
- The scratch probe `.scratch/test_probe_32.py` covers this module. Its workbook
  includes a `union` with empty and missing members, and an `except` with direct,
  empty, missing and nested `union` members.
- Existing tests that cover this step: `tests/test_tool_snapshot.py`, run on its own
  and in the full suite.
- Slow or integration tests: none.

## Commit

`refactor(tools): type and lint clean-up of filters`
