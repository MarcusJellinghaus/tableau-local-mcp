# review-plan review log 1

## Round 1 — 2026-12-27

**Findings**:

pr_info/steps/step_3.md:64 — high — The "Failed save" test makes the file read-only, but the read-only check runs before the strip (step_3.md:47-48). So the save fails before any stripping happens, and the test can't catch an implementation that strips the cached tree in place. It doesn't check the issue's requirement that a failed save keeps the fingerprint in memory. Make the save fail after `_write_temp` instead (e.g. monkeypatch `os.replace` in `workbook_io` to raise `OSError`), then assert that `ToolFailure` is raised, that the cached tree still has the 9 names, and that the edit is still in memory.
pr_info/steps/step_6.md:52 — medium — The new `BEFORE["SAVE-07"]` test names no file to go in. Name the test file (e.g. `tests/test_llm_test_run.py`, next to `test_select`) so the step can be built without guessing.

**Decisions**:

tasks

- In pr_info/steps/step_3.md (around line 64), change the "Failed save" test so the save fails after `_write_temp` instead of at the read-only check: monkeypatch `os.replace` in `workbook_io` to raise `OSError`. Then assert that `ToolFailure` is raised, that the cached tree still has all 9 fingerprint names, and that the edit is still in memory.
- In pr_info/steps/step_6.md (around line 52), name the test file for the new `BEFORE["SAVE-07"]` test: `tests/test_llm_test_run.py`, next to `test_select`.

**Changes**:

applied
applied
applied

## Round 2 — 2026-12-27

**Findings**:

pr_info/steps/step_2.md:75 — medium — The test "`strip` on a clean file returns 0 and leaves the bytes and `st_mtime_ns` unchanged" doesn't say which file it runs on. If it runs on `SAMPLE`, a buggy implementation that writes clean files would rewrite the tracked `tests/sample_workbooks/basic/demo.twbx` during the test run. Run it on a copy in `tmp_path` instead.
pr_info/steps/step_4.md:69 — medium — "`strip` … clean file → 0, and the file is unchanged" has the same gap. So does the "another good file in the same call" case for `strip` (step_4.md:70) if `SAMPLE` is the good file: a regression would write to the tracked sample. Name copies in `tmp_path` for every file that `strip` gets.

**Decisions**:

tasks

- In pr_info/steps/step_2.md (around line 75), say that the "`strip` on a clean file returns 0 and leaves the bytes and `st_mtime_ns` unchanged" test runs on a copy of the sample in `tmp_path`, not on `SAMPLE`, so a buggy implementation cannot rewrite the tracked `tests/sample_workbooks/basic/demo.twbx`.
- In pr_info/steps/step_4.md (around lines 69-70), say that every file passed to `strip` is a copy in `tmp_path`. This covers the "clean file → 0, file unchanged" case and the "another good file in the same call" case. No `strip` test runs on the tracked `SAMPLE`.

**Changes**:

applied
applied
applied

## Round 3 — 2026-12-27

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
