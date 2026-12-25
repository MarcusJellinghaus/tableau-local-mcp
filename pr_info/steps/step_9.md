# Step 9 — `filters.py`: list relative date filters in their stored form

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_9.md`). Implement step 9 only:
> write the tests in `tests/tools/test_filters.py` (new) first, see them fail, then change
> `src/tableau_local_mcp/tools/filters.py`. All checks must pass; finish with one commit.

## WHERE

- `src/tableau_local_mcp/tools/filters.py`
- `tests/tools/test_filters.py` (new; uses the `write_twb` and `run_tool` fixtures)

## WHAT

`_parse_filter_element(filt) -> dict[str, str]` (relative-date branch only).

## HOW

Replace the branch that reads the non-existent `period-type`, `anchor-type`, `count` attributes with one
that reads `period-type-v2`, `first-period`, `last-period`, `include-future`.

## ALGORITHM

```
if filt.get("class") == "relative-date":
    details_parts.append(
        f"Relative date: {filt.get('period-type-v2', '?')}, periods "
        f"{filt.get('first-period', '?')} to {filt.get('last-period', '?')}, "
        f"include future: {filt.get('include-future', '?')}"
    )
```

## DATA

Detail line, e.g. `Relative date: month, periods -2 to 0, include future: true`.

## TESTS

`tests/tools/test_filters.py`:
- Worksheet with the relative-date filter from the summary's example → `tableau_list_filters` reply
  contains `Relative date: month, periods -2 to 0, include future: true` (today "last ? ? (anchor: ?)").

Slow / integration tests: none.
