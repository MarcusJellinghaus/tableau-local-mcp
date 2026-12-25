# review-plan review log 1

## Round 1 — 2026-12-25

**Findings**:

pr_info/steps/summary.md:62 — medium — The shared move procedure says to delete the destination file if `git status` shows the dry run left it behind. In step 5 the destination is the existing tracked `tools/tooltips.py`, so following this literally would delete real code. Make the clean-up apply only to new destination files, and say what step 5 does if the dry run modifies `tooltips.py` (for example: stop and report).
pr_info/steps/step_2.md:47 — low — Unlike step 1 (`step_1.md`, the `test_round_trips.py` import bullet), step 2 does not say to undo any other import form `move_symbol` writes into `tests/test_round_trips.py`. The issue requires the plain `from tableau_local_mcp.tools import encodings, formatting` form, so add the same "undo" instruction here.

**Decisions**:

tasks

- In pr_info/steps/summary.md around line 62, limit the shared move procedure's clean-up rule (delete the destination file if `git status` shows the dry run left it behind) to destination files that did not exist before the step. Add an explicit instruction for step 5, where the destination is the existing tracked `tools/tooltips.py`: if the dry run modifies `tooltips.py`, stop and report. Do not delete or revert it.
- In pr_info/steps/step_2.md around line 47, add the same instruction step_1.md gives for `tests/test_round_trips.py`: undo any other import form that `move_symbol` writes there, and keep only the plain `from tableau_local_mcp.tools import encodings, formatting` import the issue requires.

**Changes**:

applied
applied
applied

## Round 2 — 2026-12-25

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
