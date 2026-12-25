# review-plan review log 1

## Round 1 — 2026-12-26

**Findings**:

pr_info/steps/step_1.md:148 — medium — The order of setup steps for `test_failed_save_keeps_original_and_edits` is not stated. For `.twbx`, `_add_field` extracts the workbook with `tempfile.mkdtemp`. If `tempfile.tempdir` is pointed at `tmp_path / "temp"` before the edit, that extraction folder lands in `temp`, and the "temp is empty" assertion fails. Say that `tempdir` is set after `_add_field`, as the current tests do.
pr_info/steps/summary.md:51 — low — The summary says all five accepted behaviour changes "are documented in the README". Step 2 (`pr_info/steps/step_2.md:30-35`) adds only the two Windows notes the issue requires: a workbook open elsewhere, and file permissions. Either narrow the summary sentence to those two, or add the folder, POSIX owner/group and private `.twbx` notes to step 2.

**Decisions**:

tasks

- In pr_info/steps/step_1.md (around line 148), state the setup order for test_failed_save_keeps_original_and_edits: call _add_field first, then point tempfile.tempdir at tmp_path / "temp", matching the current tests. Otherwise the .twbx extraction folder from tempfile.mkdtemp lands in temp and the 'temp is empty' assertion fails.
- In pr_info/steps/summary.md (around line 51), narrow the sentence claiming all five accepted behaviour changes are documented in the README. Say that only the two Windows notes from step 2 are documented: a workbook open elsewhere, and file permissions.

**Changes**:

applied
applied
applied

## Round 2 — 2026-12-26

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
