# review-plan review log 2

## Round 1 — 2026-12-24

**Findings**:

pr_info/steps/step_1.md:88 — high — The xfail `reason` still says `#<N>`, and lines 94-95 still say "if no issue number was handed over, write `.blocked.txt` and stop". The bug issue now exists as #37 (see the comment on #6), so as written step 1 either stops or depends on a hand-over that never happens. Fix: put `#37:` into the `reason` string and delete the `.blocked.txt` sentence on lines 94-95.
pr_info/steps/summary.md:68 — high — Step 0 still tells the implementation supervisor to file the `tableau_create_worksheet` bug issue. #37 is already filed, so following step 0 would create a duplicate issue. Fix: remove step 0 and change lines 35-37 to "tracked in #37; the xfail `reason` names #37" in place of "filed in step 0".

**Decisions**:

tasks

- In pr_info/steps/step_1.md around line 88, replace `#<N>` in the xfail `reason` string with `#37:`, and delete the sentence on lines 94-95 that says to write `.blocked.txt` and stop if no issue number was handed over.
- In pr_info/steps/summary.md, remove step 0 (around line 68), which files the `tableau_create_worksheet` bug issue, and change lines 35-37 from "filed in step 0" to "tracked in #37; the xfail `reason` names #37".

**Changes**:

applied
applied
applied

## Round 2 — 2026-12-24

**Findings**:

pr_info/steps/step_1.md:92 — low — The plan says `raises=AssertionError` limits the expected failure to the XPath assertion, but `_save` also raises `AssertionError` (on the `.bak` check). So in the `worksheet` case, a failure in the save/backup check also counts as the expected xfail. To actually limit it to the XPath check, either reword the sentence ("limits it to assertion failures") or, when the tool reply starts with "Error", skip `_save` for the xfail case.

**Decisions**:

tasks

- In pr_info/steps/step_1.md around line 92, reword the sentence about `raises=AssertionError`: say it limits the expected failure to assertion failures (including the `.bak` check in `_save`), not only to the XPath assertion. Leave the test design unchanged.

**Changes**:

applied
applied

## Round 3 — 2026-12-24

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
