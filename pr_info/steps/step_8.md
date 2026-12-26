# Step 8: Worksheets

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_8.md`):
convert `tools/worksheets_create.py`, `worksheets_manage.py`, `worksheets_modify.py` and
`worksheets_combo.py` following the routine in the summary. Write the tests first. One
commit.

## WHERE

- `src/tableau_local_mcp/tools/worksheets_create.py`, `worksheets_manage.py`,
  `worksheets_modify.py`, `worksheets_combo.py`
- `tests/tools/test_worksheets_create.py`, `test_worksheets_manage.py`,
  `test_worksheets_modify.py`, `test_worksheets_combo.py`, `tests/conftest.py`
  (`sheet_workbook` keeps its `"Created worksheet" in reply` check),
  `tests/test_round_trips.py`, `tests/test_tool_failures.py`

## WHAT

- Routine in all four modules; the narrow `except ValueError` handlers go
  (`worksheets_create` ~117, `worksheets_manage` ~150 and ~362, `worksheets_modify` ~115,
  ~307 and ~440, `worksheets_combo` ~128).
- `worksheets_modify` helper raising `ValueError` (~215) → `ToolFailure`.
- Failures worded differently → raise: `worksheets_create` "Multiple datasources.
  Please specify datasource_name…" and "Datasource not found. Available: …" (~143);
  `worksheets_modify` "No changes specified. Provide
  mark_type…" and "No changes specified. Provide rows or cols.".
- Normal replies stay: "No worksheets found.", "… already has the standard size; …".
- Worksheet names, captions: a control character still reaches lxml's `ValueError`
  (unexpected, `isError: true`); no check is added here.

## HOW

As in the routine.

## ALGORITHM

None beyond the routine.

## DATA

Unchanged replies on success.

## TESTS

- The four tool test files: routine; explicit tests for the four replies worded
  differently (incl. "Datasource not found" from `tableau_create_worksheet`); a test that "already has the standard size" is a normal reply.
- `tests/test_round_trips.py::test_create_worksheet_unknown_measure_filter`:
  `startswith("Error: Could not resolve fields:")` → `pytest.raises(ToolFailure,
  match="^Could not resolve fields:")`.
- `tests/test_tool_failures.py`: remove the four modules; one row each (e.g.
  `tableau_rename_worksheet` with an unknown worksheet → `not found`).

Slow or integration tests: none.
