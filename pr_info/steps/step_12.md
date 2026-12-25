# Step 12 — `field_dependencies.py`: find fields used in all sort forms

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_12.md`). Implement step 12 only:
> write the tests in `tests/test_sort_tools.py` first, see them fail, then change
> `src/tableau_local_mcp/tools/field_dependencies.py`. All checks must pass; finish with one commit.

## WHERE

- `src/tableau_local_mcp/tools/field_dependencies.py` (worksheet loop in `tableau_get_field_dependencies`)
- `tests/test_sort_tools.py`

## WHAT

The loop `for sort in table.findall(".//sort")`.

## HOW

- Import `_SORT_TAGS` from `tableau_local_mcp.xml_helpers`.
- Replace `table.findall(".//sort")` with `table.iter(*_SORT_TAGS)`; the `column` / `using` check stays.

## ALGORITHM

None (one-line change).

## DATA

Report lines unchanged; a worksheet whose sort uses the field now lists "Sort".

## TESTS

`tests/test_sort_tools.py`:
- Worksheet whose view holds `<computed-sort column="[ds].[none:Region:nk]" using="[ds].[sum:Amount:qk]"/>`
  → `tableau_get_field_dependencies(field_name="Amount")` reply contains `Sort` for that worksheet;
  same for `<manual-sort column="[ds].[none:Region:nk]">` with `field_name="Region"` (fails today).

Slow / integration tests: none.
