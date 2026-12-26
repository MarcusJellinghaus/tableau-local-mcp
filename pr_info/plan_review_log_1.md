# review-plan review log 1

## Round 1 — 2026-12-26

**Findings**:

pr_info/steps/step_1.md:77 — medium — No test covers the constraint that the type check runs on the resolved path, not the given one. On Windows, an existing `ok.TWB.` or `ok.TWB ` should still be accepted while the message keeps the given spelling. A check on `filepath` would pass every planned test. Add a Windows-only case (skipif, like `test_windows_letter_case`) to the `_check_path` tests in `tests/test_file_types.py`: an existing `ok.TWB.` is accepted.
pr_info/steps/step_2.md:38 — low — The `DEMO.TWB` test calls `tableau_list_fields(DatasourceSelector(...))` while the case-sensitive `DatasourceSelector` filepath validator still exists (it is removed in step 3). The plan should say the archive itself must have a lower-case `.twbx` name, or the test fails at validation instead of exercising `_twb_entry_name`.
pr_info/steps/summary.md:41 — low — The new `tests/test_file_types.py` does not mirror the source structure that the knowledge base asks for. Its `_check_path` and `_twb_entry_name` tests belong with `workbook_io`, and the `_extract_names` test in step 2 (`step_2.md:40`) belongs in the existing `tests/test_hyper_engine.py`.

**Decisions**:

tasks

- In pr_info/steps/step_1.md, add a Windows-only test (skipif on non-Windows, like `test_windows_letter_case`) to the planned `_check_path` tests. It creates an existing file `ok.TWB.` and asserts that the path is accepted, which shows the type check runs on the resolved path. If the plan includes a rejection case, also assert that the error message keeps the spelling the caller gave.
- In pr_info/steps/step_2.md, state that the `DEMO.TWB` test archive must have a lower-case `.twbx` name, for example `demo.twbx`. The case-sensitive `DatasourceSelector` filepath validator is still present in step 2, and the test must reach `_twb_entry_name` instead of failing at validation.
- In pr_info/steps/summary.md and the step files, put the planned tests where the source structure says they belong, not in a new `tests/test_file_types.py`. The `_check_path` and `_twb_entry_name` tests go in the test module that mirrors `workbook_io`. The `_extract_names` test from step_2.md goes in the existing `tests/test_hyper_engine.py`.

**Changes**:

applied
applied
applied
applied

## Round 2 — 2026-12-26

**Findings**:

`pr_info/steps/step_3.md:67` — low — The test that `WorkbookPath` strips the path checks `models_common.py`, but the plan puts it in `tests/tools/test_workbook.py`. The knowledge base wants tests to mirror the source layout, so it belongs in `tests/test_models_common.py`.

**Decisions**:

tasks

- In pr_info/steps/step_3.md, move the planned test that checks `WorkbookPath` strips the path from `tests/tools/test_workbook.py` to `tests/test_models_common.py`, so it mirrors `models_common.py`. Update any reference to its location in pr_info/steps/summary.md.

**Changes**:

applied
applied

## Round 3 — 2026-12-26

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
