# review-plan review log 1

## Round 1 — 2026-12-30

**Findings**:

pr_info/steps/step_2.md:35 — medium — The locked-screen rule, including what a test run does ("note it in the tracker, the row stays `todo`"), goes only into "Lists > Stopping", which is list-only. A test-run session follows sections 1–7 and never reaches it. Add a short pointer in section 4 step 2, where switching and quitting happen, so the test-run part of the requirement can be reached.
pr_info/steps/step_2.md:21 — low — The folder deletion lives in "Per check", but a check posted as `got stuck` goes through the decision table, not through "Per check". The folder of the aborted start would then stay, although the issue says it is deleted after "posted if `not testable`". Say that the deletion also applies to the `got stuck` post.
pr_info/steps/step_1.md:20 — low — The step 5 paragraph covers list mode and also a continued test run that needs no new workbooks. Item 2 does not say which of the two gets the preparation request and "go on without waiting". The issue asks for list mode only, so limit the change to list mode.
pr_info/steps/step_1.md:53 — low — The leftover search for `20 to 25 seconds` gives a false failure if the new sentence is written as "bigger workbooks took 20 to 25 seconds". Fix the exact new wording, or search for `Loading takes` instead.

**Decisions**:

tasks

- In pr_info/steps/step_2.md, add a short pointer in section 4 step 2 (where switching and quitting happen) to the locked-screen rule, so test-run sessions can reach it: when the screen is locked during a test run, note it in the tracker and the row stays `todo`. Keep the full rule in "Lists > Stopping".
- In pr_info/steps/step_2.md "Per check" (around line 21), say that the folder of the aborted start is also deleted when the check is posted as `got stuck` through the decision table, not only when it is posted as `not testable`.
- In pr_info/steps/step_1.md item 2 (around line 20), limit the preparation request and "go on without waiting" change to list mode only. Do not apply it to a continued test run that needs no new workbooks.
- In pr_info/steps/step_1.md (around line 53), change the leftover check so the new sentence can't trigger it by mistake: search for `Loading takes` instead of `20 to 25 seconds`, or pin the exact new wording so it doesn't contain `20 to 25 seconds`.

**Changes**:

applied
applied
applied
applied
applied

## Round 2 — 2026-12-30

**Findings**:

pr_info/steps/step_2.md:21 — medium — The folder is deleted only in "Per check" and on a `got stuck` post. Two other paths are missed. (1) The decision table's "tick only" row ticks a check whose result was posted before an abort, and Ticking step 1 now writes `<issue>-<N>/body.md` into the folder. (2) A `not testable` post that was cut off before cleanup. In both cases the folder is created or left and never deleted, which goes against the issue ("deletes the folder … after the check's last step (ticked, or posted if `not testable`)"). Fix: say the folder is deleted after every tick or `not testable` post, wherever it happens.
pr_info/steps/step_2.md:41 — medium — Item 4 edits section "4. Run" step 2, but WHERE (lines 11–12) names only "Lists" subsections. ALGORITHM (lines 61–63) has no search that checks the pointer exists, so the TESTS item (line 75) does not cover this edit, and the precondition "sections named in WHERE" leaves section 4 out. Add section 4 step 2 to WHERE, and add a search such as `locked screen` → expect section 4 step 2 and "Stopping".
pr_info/steps/summary.md:27 — low — The summary says the locked-screen rule "is said once, in 'Stopping', including what a test run does". Step 2 item 4 also puts the test-run part ("note it in the tracker, the row stays `todo`") in section 4 step 2, so the two texts disagree. Align the summary with step 2.

**Decisions**:

tasks

- In pr_info/steps/step_2.md (around line 21), restate the folder-deletion rule so it applies wherever a check ends: the folder is deleted after every tick or `not testable` post, including the decision table's "tick only" row (whose Ticking step 1 writes `<issue>-<N>/body.md`) and a `not testable` post that was cut off before cleanup.
- In pr_info/steps/step_2.md, add section "4. Run" step 2 to WHERE (lines 11–12). In ALGORITHM (lines 61–63), add a search such as `locked screen` that expects hits in section 4 step 2 and in "Stopping", so the TESTS item covers the new pointer.
- In pr_info/steps/summary.md (around line 27), align the locked-screen sentence with step 2: the full rule lives in "Stopping", and section 4 step 2 has a short pointer covering the test-run case (note it in the tracker, the row stays `todo`).

**Changes**:

applied
applied
applied
applied

## Round 3 — 2026-12-30

**Findings**:

`pr_info/steps/step_2.md:28` — medium — The plan has two rules that clash when checks share a file. Each check's folder is deleted after that check's last step, but a shared file must stay until the last check in the session that uses it. The plan never says which folder holds the shared file, or that deleting that folder waits until the last check that uses it. Read literally, the shared file is deleted after the first check. Fix: say the shared file lives in the first check's folder, and that folder is deleted only after the last check in this session that uses it.

**Decisions**:

dismiss

**Changes**:

dismiss
