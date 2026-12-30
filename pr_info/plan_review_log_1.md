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
