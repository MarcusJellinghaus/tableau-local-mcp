# review-implementation review log 1

## Round 1 — 2026-12-29

**Findings**:

`.claude/skills/tableau_ui_test/SKILL.md:142` — low — The note's times stop at the minute (`10:02Z`, lines 182-186), but they are compared with GitHub comment times, which have seconds. Suppose a result is posted and a repeat is asked within the same minute. The old result then counts as newer than the `repeat asked` line, and the repeat gets only a tick. Fix: write seconds in note lines (`10:02:41Z`).

`.claude/skills/tableau_ui_test/SKILL.md:131` — low — "Start with section 1" makes the worker run the whole preparation before it picks a list. That includes opening and quitting `demo.twbx`. So `next` with nothing open, or a check that only needs a tick, still needs the Mac, screen control and Tableau. The issue says to test the way in only "before the first check of a session", and the step 2 algorithm picks first.

`.claude/skills/tableau_ui_test/SKILL.md:162` — low — Per check step 2 says only "open it, look, quit Tableau" and doesn't point to section 4 step 2. That step holds the load wait of 20-25 s, choosing "Don't Save" in the quit dialog, and the 7 s wait before the next file. Fix: add a pointer to it, so list mode drives Tableau the same way as test runs.

`.claude/skills/tableau_ui_test/SKILL.md:38` — low — In list mode, step 6 opens `demo.twbx` to request access, and step 7 then opens `demo.twbx` again. Tableau starts a new copy per file and screen control reaches only the first, so the text should say the file is opened once for both steps. Separately, "no answer → stop and note it in the tracker" has no target in list mode: lists have no tracker. It should say the local note.

`.claude/skills/tableau_ui_test/SKILL.md:59` — low — The tracker header gets the counter `Cases since the last stock-taking: 7 of 20`, but nothing says when it goes up or back to zero. Section 4 step 2.4 and section 6 don't mention it. Counting "across sessions with the tracker header" (line 95) only works if the counter is kept up to date.

**Decisions**:

tasks

- In .claude/skills/tableau_ui_test/SKILL.md (around line 142 and the note examples at lines 182-186), write note-line times with seconds (e.g. `10:02:41Z`) and say they must carry seconds, so a result and a `repeat asked` line in the same minute compare correctly with GitHub comment times.
- In .claude/skills/tableau_ui_test/SKILL.md around line 131, stop list mode from running all of section 1 before it picks a list. Pick the list and check first, as the step 2 algorithm does. Run the preparation, including testing the way in with `demo.twbx`, only before the first check of a session that actually needs Tableau. `next` with nothing open, and a check that only needs a tick, must not need the Mac, screen control or Tableau.
- In .claude/skills/tableau_ui_test/SKILL.md around line 162 (per-check step 2, 'open it, look, quit Tableau'), add a pointer to section 4 step 2. That step holds the 20-25 s load wait, choosing 'Don't Save' when quitting and the 7 s wait before the next file, so list mode drives Tableau the same way as test runs.
- In .claude/skills/tableau_ui_test/SKILL.md around line 38 (steps 6-7), say that in list mode `demo.twbx` is opened once for both the access request and the way-in test, because Tableau starts a new copy per file and screen control reaches only the first. Also change 'no answer → stop and note it in the tracker' so that in list mode it points to the local note, since lists have no tracker.
- In .claude/skills/tableau_ui_test/SKILL.md, define when the tracker-header counter `Cases since the last stock-taking: N of 20` goes up (after each case, in section 4 step 2.4) and when it goes back to zero (at stock-taking, in section 6). Then the cross-session counting described at line 95 works.

**Changes**:

applied
applied
applied
applied
applied
applied

## Round 2 — 2026-12-29

**Findings**:

`.claude/skills/tableau_ui_test/SKILL.md:44` — medium — Test runs now stop after four looks and restart after `/clear`, and nothing tells the restarted session to reuse what the last one created. That restart path is "continue at its first `todo` row" (line 24), then section 1 (with the cost question) and section 4 step 1 (line 76: run `tests/llm_test_run.py`). A restarted session can rebuild workbooks it already has, paying again for every case, about every four cases. Fix: on continuing, skip step 1 for rows whose `Workbook` column is filled, and skip the cost question.

`.claude/skills/tableau_ui_test/SKILL.md:212` — low — "Open only copies" contradicts steps 6–7 (line 38), which open the original `tests/sample_workbooks/basic/demo.twbx` for the way-in test in list mode. Fix: name the way-in test on `demo.twbx` as the one exception, or open a `.scratch/` copy.

**Decisions**:

tasks

- In .claude/skills/tableau_ui_test/SKILL.md, make the restart path ('continue at its first `todo` row', line 24) reuse what the previous session made. When continuing a test run, skip section 4 step 1 (running `tests/llm_test_run.py`, line 76) for any row whose `Workbook` column is already filled, and skip the cost question in section 1. A session restarted after `/clear` must not rebuild workbooks or pay for cases again.
- In .claude/skills/tableau_ui_test/SKILL.md around line 212, remove the contradiction between 'open only copies' and steps 6–7 (line 38), which open the original `tests/sample_workbooks/basic/demo.twbx` for the way-in test. Either name that way-in test as the one exception, or have steps 6–7 open a `.scratch/` copy of `demo.twbx`.

**Changes**:

applied
applied
applied

## Round 3 — 2026-12-29

**Findings**:

`.claude/skills/tableau_ui_test/SKILL.md:124` — high — A second round now needs a new session every four looks, and nothing tells a restarted session where to pick up. `/tableau_ui_test <run name> --round 2` goes back to section 7. Step 3 there says "Create the workbooks **again**", so every restart rebuilds and pays for all round-2 cases. Step 2 (lines 119-121) picks cases by the Round 1 column and the issue's state, not by whether Round 2 is already filled, so the same first cases are looked at again after every `/clear`. Line 24 promises "A session restarted after `/clear` never pays for a case again", but its restart rule covers only the plain run name. Fix: when continuing round 2, skip rows whose Round 2 column is filled. Rebuild workbooks only once per round, for example by marking in the tracker that they were rebuilt.
`.claude/skills/tableau_ui_test/SKILL.md:181` — medium — Note lines need the UTC time to the second, but the skill names no way to get it. The session has no clock, and `date -u` through Bash isn't in `allowed-tools`. So each of the about five note lines per check either prompts or carries a guessed time. A guessed time breaks the comparison with GitHub comment times when a check is repeated (line 208).

**Decisions**:

tasks

- In .claude/skills/tableau_ui_test/SKILL.md section 7 (lines 119-124), make `/tableau_ui_test <run name> --round 2` safe to restart after `/clear`. Step 2 must skip rows whose Round 2 column is already filled, so a restarted session goes on at the first unlooked round-2 case. Step 3 must rebuild the workbooks only once per round: record in the tracker that the round-2 workbooks were rebuilt, and skip the rebuild when that mark is there. Extend the restart rule near line 24 to cover `--round 2`, so its promise that a restarted session 'never pays for a case again' holds for second rounds too.

**Changes**:

applied
applied

## Round 4 — 2026-12-29

**Findings**:

`.claude/skills/tableau_ui_test/SKILL.md:197` — high — List mode never releases screen control. The "Stopping" section doesn't call `app_release`, and "Per check" points only to section 4 step 2, never to step 4 (Tidy up, which releases it for test runs). So after four checks, after "Nothing left to do", or after a stop, the worker still holds the screen-control lock. A session holding that lock long after it last used it is the first failure named in #242, and it would block the single checks that must run in whichever session holds screen control (epic #213). Fix: after the last look of a session, check that `status` says `not running`, then call `app_release`, before asking for `/clear` or reporting "Nothing left to do".

**Decisions**:

tasks

- In .claude/skills/tableau_ui_test/SKILL.md, make list mode release screen control. In the 'Stopping' section (around line 197), and in each place list mode ends a session (after the fourth check, on 'Nothing left to do', and on a stop), check after the last look of the session that `status` reports `not running`, then call `app_release`, before asking for `/clear` or reporting 'Nothing left to do'. Also have 'Per check' point to section 4 step 4 (Tidy up), as it already points to step 2, so list mode and test runs release the lock the same way.

**Changes**:

applied
applied

## Round 5 — 2026-12-29

**Findings**:

`.claude/skills/tableau_ui_test/SKILL.md:44` — high — Test runs now stop after four looks and send the user to `/clear` ("Then update the tracker or the note and ask the user to type `/clear`"), but this path never runs the tidy-up in section 4 step 4 (`status` says `not running`, then `app_release`). Before this branch, a test run reached step 4 at its end. Now it ends every four looks without step 4, so the session keeps the screen-control lock. A lock held long after its last use is the first failure #242 names, and it blocks the single checks of epic #213. Round 4 fixed this only for list mode ("Stopping", line 199). Fix: in the "Per session" bullet, release screen control before asking for `/clear` in test runs too: `status` says `not running`, then `app_release`.

**Decisions**:

tasks

- In .claude/skills/tableau_ui_test/SKILL.md, in the 'Per session' bullet around line 44, release screen control in test runs before asking the user to type `/clear`. After the fourth look, check that `status` reports `not running`, then call `app_release`, and only then update the tracker or the note and ask for `/clear`. This is the same tidy-up as section 4 step 4, and the same release list mode already does under 'Stopping' (line 199).

**Changes**:

applied
applied
