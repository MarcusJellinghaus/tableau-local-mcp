# Step 14: Remove the last `Error` reply checks from the tests

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_14.md`):
no tool returns `Error…` text any more, so remove the transitional `Error` alternative in
`tests/test_failed_calls.py` and the multi-module test sets from step 2, and every remaining test check on replies starting with
`Error`. Tests only. One commit.

## WHERE

- `tests/test_failed_calls.py`
- `tests/test_project_dir.py`, `tests/test_xml_helpers.py`, `tests/test_name_lookups.py`
- any file under `tests/` that still holds `startswith("Error")` (search for it)

## WHAT

- `tests/test_failed_calls.py`: replace `_outcome` with `with pytest.raises(ToolFailure):`
  for rows with `expected is None`; rows with an `expected` text compare the reply.
  Delete `assert not reply.startswith("Error")` in the setup loop. Update the docstring
  of `_drop_dashboard_size` ("A reply that does not start with \"Error\"" → what it
  returns).
- The multi-module sets from step 2
  (`test_project_dir.py::test_all_tools_with_a_filepath_refuse_outside_paths`,
  `test_xml_helpers.py::test_name_only_a_copy_uses_is_an_error_and_changes_nothing`, the
  dashboards, dashboard_tree and annotations rows of `test_name_lookups.py`): drop the
  `Error` reply alternative; each failing call is `with pytest.raises(ToolFailure,
  match=...)`, and the message checks run on the exception's message.
- Elsewhere: a check that a call failed (`reply.startswith("Error")`) →
  `pytest.raises(ToolFailure, match=...)`; a check that it didn't
  (`not reply.startswith("Error")`) → delete.
- Leave `tests/llm_test_run.py` and `tests/test_llm_test_run.py` for step 15.

## HOW

Search `tests/` for `startswith("Error")` and `"Error` until only `llm_test_run.py` and
its test remain.

## ALGORITHM

None.

## DATA

None.

## TESTS

The changed tests themselves; the full run stays green.

Slow or integration tests: none.
