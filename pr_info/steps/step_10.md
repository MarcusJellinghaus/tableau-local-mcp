# Step 10: Groups, sets, parameters, custom SQL

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_10.md`):
convert `tools/groups_bins.py`, `sets.py`, `parameters.py` and `custom_sql.py` following
the routine in the summary. Write the tests first. One commit.

## WHERE

- `src/tableau_local_mcp/tools/groups_bins.py`, `sets.py`, `parameters.py`, `custom_sql.py`
- `tests/tools/test_groups_bins.py`, `test_sets.py`, `test_parameters.py`, the custom SQL
  tests (search `tableau_list_custom_sql` in `tests/`), `tests/test_failed_calls.py`
  (rows `group`, `bin`), `tests/test_tool_failures.py`

## WHAT

- Routine in all four modules. Used names ("A group/bin/set named '…' already exists…",
  "Parameter '…' already exists.") → raise.
- `parameters.py`: "No parameters found in this workbook." from
  `tableau_remove_parameter` and `tableau_modify_parameter` → raise; the same text from
  `tableau_list_parameters` stays a normal reply. "No changes specified. Provide at least
  one of: new_value…" → raise. "Parameter '…' not found. Available: …" from
  `tableau_remove_parameter` (~379) and `tableau_modify_parameter` (~480) → raise (keep
  the list). Values out of range → raise.
- `sets.py`: "Set '…' not found in datasource '…'." from `tableau_remove_set` (~385) →
  raise (a remove tool that can't find the named set; no `Error` prefix, so the scan
  misses it).
- `groups_bins.py`: two input checks that raise `ToolFailure` before any element is
  built, replacing what only the deleted `except Exception` caught today:
  `tableau_add_group` refuses a group whose members are not a list of text (today
  `groups={"North": 1}` fails with `TypeError` in the member loop), naming the group
  label; `tableau_add_bin` refuses a non-finite `bin_size` (`math.isfinite`; today
  `inf` passes `gt=0` and fails with `OverflowError` in `int(params.bin_size)`).
- Normal replies stay: "No sets found in datasource…".
- pydantic validators keep `ValueError`.

## HOW

As in the routine.

## ALGORITHM

None beyond the routine.

## DATA

Unchanged replies on success.

## TESTS

- Routine for the tool test files.
- Explicit tests: remove and modify parameter on a workbook without parameters raise
  `ToolFailure` matching `No parameters found`; list parameters on it returns the text;
  modify parameter without changes raises matching `No changes specified`; remove and
  modify parameter with an unknown name raise `ToolFailure` matching `not found` and
  `Available`.
- `tests/tools/test_sets.py`: `tableau_remove_set` with an unknown set name raises
  `ToolFailure` matching `not found`.
- `tests/tools/test_groups_bins.py`: `tableau_add_group` with `groups={"North": 1}`
  raises `ToolFailure` naming `North`; `tableau_add_bin` with `bin_size=float("inf")`
  raises `ToolFailure`. Both leave the cached workbook unchanged.
- `tests/test_failed_calls.py`: rows `group` and `bin` now raise `ToolFailure` (covered
  by the step 2 `_outcome` helper; no change to the rows).
- `tests/test_tool_failures.py`: remove the four modules; one row each (e.g.
  `tableau_remove_set` with an unknown set → `not found`).

Slow or integration tests: none.
