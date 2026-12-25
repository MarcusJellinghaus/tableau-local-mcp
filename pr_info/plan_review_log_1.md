# review-plan review log 1

## Round 1 — 2026-12-25

**Findings**:

pr_info/steps/step_1.md:81 — medium — The `tableau_add_relative_date_filter` cases (lastn, current, todate, `Two`, `NoTable`, `NoView`) have no case for a worksheet in a workbook with no datasources (fixture C). Step 5 deletes the `if ds is None` branch, so the path where `_find_ws_datasource` raises `ValueError` is the one behaviour risk in that tool, and the probe never runs it. The issue asks for "one, two and no datasources". Add a relative-date-filter case on a fixture C worksheet. Also say explicitly that fixture C contains a worksheet, which the "datasource count 0" case on line 79 already needs.
pr_info/steps/step_1.md:84 — low — `tableau_add_sort` also calls `_find_ws_datasource`, but has no no-datasources case. Add one on fixture C, as for the relative date filter.
pr_info/steps/step_8.md:30 — medium — If a diff value does not match the client-visible table, the step says to correct `summary.md` "so the PR lists the real texts". The issue fixes these 13 texts exactly, so a mismatch means the source is wrong. Fix the module docstring and rerun the probe; don't change the summary to match.

**Decisions**:

tasks

- In pr_info/steps/step_1.md (around line 79-81), state explicitly that fixture C (workbook with no datasources) contains a worksheet, and add a `tableau_add_relative_date_filter` probe case that targets a fixture C worksheet so the `_find_ws_datasource` ValueError path (left after step 5 removes the `if ds is None` branch) is exercised.
- In pr_info/steps/step_1.md (around line 84), add a `tableau_add_sort` probe case on a fixture C worksheet (no datasources), mirroring the relative-date-filter no-datasources case.
- In pr_info/steps/step_8.md (around line 30), change the mismatch instruction: if a diff value does not match the client-visible table fixed by the issue, fix the module docstring in the source and rerun the probe; do not edit summary.md to match the source.

**Changes**:

applied
applied
applied
applied

## Round 2 — 2026-12-25

**Findings**:

`pr_info/steps/step_1.md:12` — medium — The precondition `git diff origin/main -- src/` must be empty compares the working tree with the current `origin/main`. Clean-ups #31–#35 run in parallel. If one merges before implementation starts, the diff is no longer empty, because this branch doesn't have those changes. Step 1 then blocks even though none of the seven modules was touched. Fix: limit the check to the seven module paths and compare with the merge base (`git diff origin/main...HEAD -- <seven modules>`), or just check that each module still has its header lines.

`pr_info/steps/step_1.md:116` — medium — The TESTS item for step 1 never runs the existing pytest suite or `tests/test_tool_snapshot.py`. The only existing tests that call these tools cover `tableau_list_fields` and `tableau_save_workbook`, both in `workbook.py`. Under this plan, those tests and the snapshot test first run in step 8, so a regression from step 1 would go unnoticed through six more commits. Fix: add "run `run_pytest_check` (full suite, plus `tests/test_tool_snapshot.py` on its own)" to the TESTS item of step 1, and of steps 2–7 the same way.

**Decisions**:

tasks

- In pr_info/steps/step_1.md (around line 12), replace the precondition `git diff origin/main -- src/` must be empty with a check limited to the seven module paths against the merge base: `git diff origin/main...HEAD -- <the seven module paths>` must be empty. That way, clean-ups #31–#35 merging to main in parallel cannot block step 1.
- In pr_info/steps/step_1.md (around line 116), add to the TESTS item: run `run_pytest_check` on the full suite, then run `tests/test_tool_snapshot.py` on its own. Add the same instruction to the TESTS item of each of steps 2–7 (pr_info/steps/step_2.md through step_7.md).

**Changes**:

applied
applied
applied

## Round 3 — 2026-12-25

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
