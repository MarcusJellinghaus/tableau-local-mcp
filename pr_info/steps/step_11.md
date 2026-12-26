# Step 11: Filters and sorts

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_11.md`):
convert `tools/filters.py`, `filters_datasource.py`, `filters_worksheet.py` and
`sorts.py` following the routine in the summary. Write the tests first. One commit.

## WHERE

- `src/tableau_local_mcp/tools/filters.py`, `filters_datasource.py`,
  `filters_worksheet.py`, `sorts.py`
- `tests/tools/test_filters.py`, `test_filters_datasource.py`, `test_filters_worksheet.py`,
  `test_sorts.py`, `tests/test_tool_failures.py`; new
  `tests/tools/test_filters_worksheet_failures.py` if `test_filters_worksheet.py` would
  pass 600 lines

## WHAT

- Routine in all four modules.
- Failures worded differently → raise: `filters` "Worksheet '…' not found. Available: …"
  (~172); `filters_worksheet` "Datasource not found. Available: …" (~225), "Multiple
  datasources. Please specify datasource_name…" and "No matching filters found.";
  `filters_datasource` "No matching datasource filters found."; `sorts` "No matching
  sorts found." (both places, same rule as filters).
- Normal replies stay: the `measure_filter` notes; the notes of #134 and #138 where these
  modules have them.

## HOW

As in the routine.

## ALGORITHM

None beyond the routine.

## DATA

Unchanged replies on success.

## TESTS

- Routine for the four tool test files.
- Explicit tests for "Worksheet '…' not found" (`filters`), "Datasource not found"
  (`filters_worksheet`), "Multiple datasources", "No matching filters found.",
  "No matching datasource filters found." and "No matching sorts found."; a test that a
  `measure_filter` note reply is not an error.
- `tests/test_tool_failures.py`: remove the four modules; one row each (e.g.
  `tableau_add_sort` with `{"worksheet_name": "Nope", "field_name": "Region"}` →
  `not found`).

Slow or integration tests: none.
