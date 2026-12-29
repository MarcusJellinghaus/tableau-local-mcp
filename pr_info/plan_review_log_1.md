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

## Round 2 — 2026-12-29

**Findings**:

pr_info/steps/summary.md:40 — high — The note's times (`2026-12-30 10:02`) have no time zone, but GitHub comment times are UTC. The rule "ignore `Check N:` comments older than the last `repeat asked` line" (step_2.md:35, :57) compares the two directly. East of UTC, the result posted after a repeat looks older than the repeat and is ignored. A `not testable` repeat is then started again and ends in a false `got stuck`. West of UTC, the old `not testable` comment still counts, so a repeat can never happen. Fix: write note times in UTC (ISO with `Z`) and compare them with the comment timestamps.
pr_info/steps/step_2.md:47 — medium — Ticking says to replace the literal `- [ ] N.` on one line. #241 has the template `- [ ] 10. (for #N) …` in a code block, and 10 is the next real check, so the very first real run gets two matches and `edit_file` refuses. The step should say to edit only the box outside code blocks, using the rest of its line to make the match unique.
pr_info/steps/step_2.md:27 — medium — In list mode, section 1 step 6 still says "open the first workbook, then `request_access`". At that point no check's test file exists, and opening one would come before `start` is noted. That breaks "a start counts only after the way in was tested". Say that in list mode access is requested on `demo.twbx`, the file used to test the way in.
pr_info/steps/step_2.md:31 — medium — Untrusted issues are skipped only when `next` picks the issue. The issue says to skip any issue whose title or body is marked untrusted. With `/tableau_ui_test <issue>`, a list from an untrusted author would still be worked through as instructions. Apply the skip in both ways of picking a list.
pr_info/steps/step_2.md:74 — low — The ALGORITHM has no branch for `next` when no open `tableau-ui-check` issue has a check still to do. Add: say "Nothing left to do", name the `not testable` checks, and stop.

**Decisions**:

tasks

- In pr_info/steps/summary.md:40, write the note times in UTC as ISO 8601 with a `Z` suffix (e.g. `2026-12-30T10:02Z`). In pr_info/steps/step_2.md:35 and :57, state that the `repeat asked` time is compared with the UTC timestamps of the `Check N:` comments, so a result posted after a repeat is never treated as older than that repeat.
- In pr_info/steps/step_2.md:47, change the ticking instruction: edit only the `- [ ] N.` box outside code blocks, and include the rest of that line in `old_string` so the match is unique. Otherwise the `- [ ] 10. (for #N) …` template in #241 makes `edit_file` refuse.
- In pr_info/steps/step_2.md:27 (section 1 step 6), state that in list mode access is requested on `demo.twbx`, the file used to test the way in. No check's workbook is opened before its `start` is noted.
- In pr_info/steps/step_2.md:31, skip an issue whose title or body is marked untrusted however the list was picked: by `next` and by `/tableau_ui_test <issue>`.
- In the ALGORITHM at pr_info/steps/step_2.md:74, add the branch for `next` when no open `tableau-ui-check` issue has a check still to do: say 'Nothing left to do', name the `not testable` checks, and stop.

**Changes**:

applied
applied
applied
applied
applied
applied

## Round 3 — 2026-12-29

**Findings**:

The plan covers every requirement and constraint in #242. All three steps have TESTS items that fit them: steps 1–2 edit only Markdown that no test reads, and step 3 points to the existing `plan`-fixture tests that read `tests/LLM_TEST_PLAN.md`. I found no critical or high issue, only the one medium below.

pr_info/steps/summary.md:37 — medium — Times in the local note stop at the minute (`2026-12-30T10:02Z`), but GitHub comment timestamps have seconds. The rule "ignore `Check N:` comments older than the last `repeat asked`" (step_2.md:35, :57) can then fail: an old `not testable` comment posted earlier in the same minute as the `repeat asked` line looks newer than it. A restart during that repeat would skip the check instead of finishing it. Fix: write the times with seconds (`2026-12-30T10:02:15Z`).

**Decisions**:

dismiss

**Changes**:

dismiss
