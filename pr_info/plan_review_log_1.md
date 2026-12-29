# review-plan review log 1

## Round 1 — 2026-12-29

**Findings**:

pr_info/steps/summary.md:32 — high — The rule for counting starts leaves out a decision from the issue. The issue says "Starts are counted from there", meaning from the last `repeat asked` line. Only comments are filtered by `repeat asked` (line 25), not starts. As planned, a repeat of a check that already has 2 or more starts goes straight to `got stuck` after any restart, and the step "If the session stops during a repeat, the user asks again" (line 51) can never work. Add "starts since the last `repeat asked` for this check" to the table header and to this rule, and to step_2.md:34/:55.
pr_info/steps/step_2.md:75 — medium — The ALGORITHM picks only checks whose table row is "do" or "tick only", so the "2 or more starts → post got stuck" row on line 77 is never reached. A stuck check would then stay unticked with no comment. It would still count as "still to do" under the summary's definition, so `next` keeps choosing the issue while the loop says "Nothing left to do". Include the got-stuck row in the selection.
pr_info/steps/step_2.md:48 — medium — "`save_file` writes the first line" can be read as "the first line of each session". `save_file` would then overwrite the note and erase the start history that restart and the stuck detection depend on. State that `save_file` is used only when `checks.md` does not exist yet, and never on an existing note. Same wording at summary.md:47.
pr_info/steps/step_2.md:26 — low — Section 1 step 6 ("Access. After the yes, …") is not changed for list mode. List mode asks no question, so the access step has no trigger there. Add "after the announcement" for list mode.
pr_info/steps/step_2.md:23 — low — A list is detected only by unticked boxes (`- [ ] 1.`). An unlabelled issue whose numbered boxes are all ticked would fall back to a single check instead of "Nothing left to do". Count ticked boxes (`- [x] N.`) too.

**Decisions**:

tasks

- In pr_info/steps/summary.md:32, change the start-counting rule so starts are counted only since the last `repeat asked` line for that check, matching the issue ("Starts are counted from there"). Add "starts since the last `repeat asked` for this check" to the table header and the rule. Make the same change in pr_info/steps/step_2.md:34 and :55, so that a repeat after a restart (summary.md:51) is not sent straight to `got stuck`.
- In pr_info/steps/step_2.md:75, add the '2 or more starts → post got stuck' row (line 77) to the ALGORITHM's selection. That row must be reachable, so a stuck check gets its comment and the loop no longer reports 'Nothing left to do' while `next` keeps choosing the issue.
- In pr_info/steps/step_2.md:48 and pr_info/steps/summary.md:47, state that `save_file` writes the first line only when `checks.md` does not exist yet, and is never used on an existing note. Later lines are appended, so the start history is kept.
- In pr_info/steps/step_2.md:26 (Section 1 step 6, Access), add the list-mode trigger. In list mode the access step runs after the announcement, because no yes/no question is asked.
- In pr_info/steps/step_2.md:23, detect list mode from both ticked (`- [x] N.`) and unticked (`- [ ] N.`) numbered boxes. An issue whose numbered boxes are all ticked must then give 'Nothing left to do' instead of falling back to a single check.

**Changes**:

applied
applied
applied
applied
applied
applied
