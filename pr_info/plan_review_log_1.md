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
