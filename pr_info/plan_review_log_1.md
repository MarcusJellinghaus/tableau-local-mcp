# review-plan review log 1

## Round 1 — 2026-12-25

**Findings**:

Plan review for #49 is done; no plan files were changed.

pr_info/steps/step_1.md:58 — medium — `test_save_refuses_other_extension` only saves to an output that doesn't exist yet, so the "no `*.bak`" check can never fail. The issue requires the error to come "before the backup and before any write". Add a case where the output already exists, with backup on, and assert its bytes are unchanged and no `.bak` was made. That case fails before the fix, because the old code backs up first.
pr_info/steps/step_2.md:94 — medium — The plan covers only a failed move. Nothing tests the issue's rule that a failed build leaves nothing behind, which means no `.bak` is made. That rule is the reason for the new order: build, then backup, then move. Add a test with no mocks: an existing output, backup on, `tempfile.tempdir` set to a folder that doesn't exist. Assert the result starts with `Error`, there is no `*.bak`, and the output is unchanged. It fails before the fix, because the old code backs up first.
pr_info/steps/step_2.md:35 — low — The rule "the first `.twb` entry" is copied into the save code. The issue says it must match the entry `_resolve_twb_path` reads. Two copies of the rule can drift apart, and then the save would replace a different entry from the one that was read. A small shared helper in `workbook_io.py` used by both avoids that, though `summary.md:65` says that file stays unchanged.
pr_info/steps/summary.md:62 — low — The new test file is `tests/test_save_workbook.py`. The knowledge base says tests mirror the source layout, which would be `tests/tools/test_workbook.py`. The repo's existing tests are flat, so either keep the flat layout and say so, or follow the rule.

**Decisions**:

tasks

- In pr_info/steps/step_1.md, extend `test_save_refuses_other_extension` (or add a sibling test) with a case where the output file already exists and backup is on: assert the save returns an error, the existing output's bytes are unchanged, and no `*.bak` file was created. Note that this case fails before the fix because the old code backs up first.
- In pr_info/steps/step_2.md, add a test for a failed build that uses no mocks: create an existing output, turn backup on, and set `tempfile.tempdir` to a folder that doesn't exist. Assert the result starts with `Error`, no `*.bak` exists, and the output bytes are unchanged. Note that it fails before the fix because the old code backs up first.
- In pr_info/steps/step_2.md, replace the copied 'first `.twb` entry' rule in the save code with a small shared helper in `workbook_io.py`, used by both `_resolve_twb_path` and the save path, so the save always replaces the same entry that was read. Update pr_info/steps/summary.md (around line 65) so it no longer says `workbook_io.py` stays unchanged, and list the helper there.

**Changes**:

applied
applied
applied
applied

## Round 2 — 2026-12-25

**Findings**:

pr_info/steps/summary.md:21 — low — The summary says "All changes are inside `tableau_save_workbook`", but the plan also adds the module-level `_make_backup` (summary.md:44), adds `_twb_entry_name` to `workbook_io.py` and changes `_resolve_twb_path` to use it (summary.md:63-64, step_2.md:12). Reword the sentence so it matches the Files table.
pr_info/steps/step_2.md:94 — low — The issue says that if the move fails, the `.bak` must stay. No test covers this: `test_failed_twbx_save_leaves_no_files` makes the move fail, but no output exists there, so no backup is ever made. Add one case: an existing output, backup on, and `shutil.move` monkeypatched in `workbook` to raise `OSError`. Assert that the result starts with `Error`, that the `*.bak` holds the old bytes, and that the temp folder is empty.

**Decisions**:

tasks

- In pr_info/steps/step_2.md, add a test for a failed move when an output already exists: create the existing output, turn backup on, and monkeypatch `shutil.move` in the `workbook` module to raise `OSError`. Assert the result starts with `Error`, the `*.bak` file holds the old output bytes, and the temp folder is empty.
- In pr_info/steps/summary.md:21, reword 'All changes are inside `tableau_save_workbook`' to match the Files table: the plan also adds the module-level `_make_backup` and adds `_twb_entry_name` to `workbook_io.py`, which `_resolve_twb_path` then uses.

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
