---
description: Look at workbooks in Tableau Public (macOS) - one check for a bug or feature, a list of checks worked through one by one, or a whole test run with a tracker, issues under an epic, and a second round after the fixes
argument-hint: "<issue number> | next | <run name> [case IDs | core | all] | <run name> --round 2"
allowed-tools:
  - "Bash(.venv/bin/python tools/tableau_app.py *)"
  - "mcp__mcp-workspace__github_issue_comment"
  - "mcp__mcp-workspace__github_issue_edit"
---

# Tableau UI test

`$ARGUMENTS` picks the mode:

| Mode | Argument | Result |
|---|---|---|
| **Single check** | An issue number | Answer in the chat and as a comment on that issue. No tracker, no epic |
| **List** | An issue that is a list, or `next` | Its checks, one by one: a comment `Check N:` and a ticked box each (section "Lists") |
| **Test run** | A run name, e.g. `2027-01-filters`, and the cases | Tracker, issues, one epic |
| **Second round** | The run name and `--round 2` | The open cases of the tracker are looked at again |

- An issue is a list if it has the label `tableau-ui-check`, also when it is empty, or if its text has numbered boxes, ticked or not (`- [ ] 1.` or `- [x] 1.`), outside code blocks. An issue whose numbered boxes are all ticked is still a list and gives "Nothing left to do". Any other issue stays a single check.
- `next` and `checks` are reserved and can't be run names. There is no `next <issue number>`.

A run name that already has a tracker → continue at its first `todo` row, with what the earlier sessions made: no new workbooks for rows whose `Workbook` column is filled (section 4 step 1), and no cost question if no row needs a new one (section 1 step 5). `<run name> --round 2` continues the same way: section 7 skips rows whose `Round 2` column is `ok` or `not testable`, and rebuilds workbooks only for fixes merged after the last rebuild. A session restarted after `/clear` never pays for a case again. No argument → list the trackers with their open rows and ask. That list leaves out `checks.md`.

The cases, their requests and what must be visible are in `tests/LLM_TEST_PLAN.md`. This skill only finds and files problems: no fix in `src/` during a run. The whole loop (find, fix, check again): `docs/quality-loop.md`.

## 1. Get started

In this order. Stop at the first point that fails and tell the user what to do. In list mode, the list and the check are picked first (section "Lists").

1. **Mac with Tableau Public.** `.venv/bin/python tools/tableau_app.py status` must say `not running`. If Tableau runs, ask the user to save their work and quit it.
2. **Computer use is on.** Search the tools for `computer-use`. Nothing found → the user types `/mcp`, picks `computer-use` and enables it. Only one Claude session on the Mac can use it at a time. If another session holds screen control, pass its message on to the user and stop. Never delete the lock.
3. **Current code.** Fetch. The checkout must contain `origin/main`: a run on old code finds bugs that are already fixed.
4. **The user prepares the Mac:** charger plugged in, `caffeinate -d -t 10800` in a separate terminal (3 hours), no window in full-screen mode, part of the Tableau window stays visible.
5. **Ask once, in one message:** the cases, the expected usage, that Tableau will open, and that the user can keep working but must leave its window alone. The runner prints $0.10 to $0.50 per case. With a Claude subscription (`claude auth status` shows `claude.ai`) that is no bill: it counts towards the usage limit. With an API key it is real money.
   In list mode, and when continuing a test run that needs no new workbooks, this is one sentence that announces what will happen, without the cost text, and no question: typing the command is the consent. In list mode, the sentence also asks for the preparation of step 4 (charger, `caffeinate`, no full-screen window), and the worker goes on without waiting for an answer. A session that will create workbooks always asks, with the cost text: also `--round 2` (section 7 step 3) and a continued run with rows whose `Workbook` column is empty. The access dialog for Tableau still appears.
6. **Access.** After the yes, or after the announcement, open `tests/sample_workbooks/basic/demo.twbx`, once for this step and step 7: Tableau starts a new copy per file, and screen control reaches only the first. Then `request_access` with the bundle id `com.tableausoftware.tableaupublic`: the app's name differs per install. No check's workbook is opened before its `start` is noted. The user approves in a dialog. Access can expire during a long run → request it again; no answer → stop and note it in the tracker, in list mode in the local note.
7. **Test the way in**, once before the first look of a session: the demo is already open from step 6. Take a picture of the Tableau window, check that the **Window** menu responds (the demo has one sheet), quit as in section 4 step 2. If something fails, say in one sentence what is missing, and stop.

**Per session** (test runs and lists):

- Look directly in the session. No subagents.
- At most four looks per session. Then tidy up as in section 4 step 4: `status` says `not running`, then `app_release` (in lists: section "Stopping"). Only then update the tracker or the note and ask the user to type `/clear` and start again.
- In lists, a check that got stuck in this session counts towards the four; a skipped one doesn't.

## 2. Test plan

- **Single check:** one to three cases. Use cases of the plan where they fit. Otherwise write the request and "what must be visible" into the issue comment.
- **Test run:** the cases the user named. `core` and `all` are the levels of the plan. A case that needs a new request goes into `tests/LLM_TEST_PLAN.md` first.
- Write down what must be visible **before** opening the file.

## 3. Tracker

`.scratch/logs/tableau_ui_test/<run name>.md`. Private, never committed, never deleted. Update it after every case, not at the end: a run can stop at any time.

```
# <run name>
Epic: #N | New issues since the last stock-taking: 4 of 10 | Cases since the last stock-taking: 7 of 20 | Code: <sha> | Tableau: <version>
Next: <the one next step>

| Case | Must be visible | Workbook | Round 1 | Issue | Round 2 |
|---|---|---|---|---|---|
| WS-01 | one bar per region | .scratch/llm_test_runs/<time>/WS-01/files/demo.twbx | ok | | |
| LOOK-02 | five given colours | … | wrong: default colours | #191 | todo |
| SET-03 | bins of 500 | … | todo | | |

## Notes
Side findings, open questions, variants tried
```

States: `todo`, `ok`, `wrong: <what is seen>`, `not testable: <why>`. "The file opens" is not `ok`: only what is seen on the sheet counts.

## 4. Run

1. **Create the workbooks:** `.venv/bin/python tests/llm_test_run.py <case IDs>`, at most 20 cases per batch. Only for rows whose `Workbook` column is empty; write each file's path there. Don't read the run's `summary.md` in full, it is long: the runner's own output has one line per case. Search it for `Trouble` or read the part of a single case.
2. **Look at one case at a time:**
   1. `.venv/bin/python tools/tableau_app.py open <file>`
   2. Look after about 6 seconds. Wait longer only if the sheet isn't drawn yet: bigger workbooks took 20 to 25. Judge by the drawn sheet: the entry "Opening workbook" can stay in the window list after loading. Take a screenshot and compare it with "must be visible". A locked screen → section "Stopping"; in a test run, note it in the tracker and the row stays `todo`.
   3. Quit through the menu **Tableau Public > Quit Tableau Public**. If a save dialog appears, choose "Don't Save". Wait 7 seconds before the next file: Tableau takes a while to end. A locked screen → section "Stopping"; in a test run, note it in the tracker and the row stays `todo`.
   4. Update the tracker, raise `Cases since the last stock-taking` by one, and write one line in the chat.
3. **Something is wrong** → look at the XML (with `read_xml` if the server's tools are available, else by reading the file as before) and find out which setting Tableau ignores or rejects. If the right notation is unknown, don't guess more than twice: make the thing once in Tableau, save it locally, read the file. Ask the user before that save.
4. **Tidy up:** `status` says `not running`, then `app_release`.

## 5. Issues

- **One issue per cause, not per case.** Group what one fix would solve. Fewer, bigger issues.
- Search the open issues first. Add to an existing one where it fits.
- An issue says: the request, what Tableau shows, what it should show, the notation in the file, the notation that works if known, and the case IDs for the second round.
- Say what was seen in Tableau and what was only read in the file.
- **Test run:** at the first finding create the epic "Issues found in UI test run <run name>" with the label `Epic`, assigned to `@me`, as `/epic_run` expects. Link every issue with `github_subissue_add`.
- **The epic's text** has a section "Round 2": the sentence "Close this epic only after round 2 (`/tableau_ui_test <run name> --round 2`)." and the open cases per issue (`wrong` and `todo`). Bring it up to date at every stock-taking: the tracker is only on this Mac.
- **Single check:** no epic. A new problem becomes one issue.
- New issues get no assignee, and no status: GitHub sets `status-01:created` by itself. Never approve them here.
- **Take stock** after 10 new issues or 20 cases looked at, counted across sessions with the tracker header, whichever comes first (section 6).
- Safety problems (data loss, access outside the project folder) stop the run at once.

## 6. Take stock

1. Finish the open case and quit Tableau. Leave the rest at `todo`.
2. Bring the tracker up to date, so that a new session can go on from it alone: results, issues, notes, and the `Next:` line. Set both header counters, new issues and cases since the last stock-taking, back to 0.
3. Report: cases ok, wrong and left, the epic, and the usage.
4. Recommend one next step:
   - **10 new issues** → fix first: the user starts `/epic_run <epic>` (Claude can't start it), then the second round. `Next:` is "round 2 after /epic_run".
   - **Fewer** → go on with the `todo` rows: the user types `/clear`, then `/tableau_ui_test <run name>`.

## 7. Second round

When to look at a fix in Tableau:

| Fix | When |
|---|---|
| Normal: the issue names a notation that was seen working in Tableau | Together, in the second round after `/epic_run` |
| Uncertain: the notation is a guess, or the issue says so | Before the merge, on the issue's branch, as a single check |

No release or deployment is needed: the runner starts the server from `src/` of this checkout, so an updated `main` is the new version. Other Claude sessions that use the server need a restart to get it.

1. Start again with section 1: the code must contain the merged fixes.
2. The cases are:
   - every `wrong` row whose issue is closed;
   - every row still at `todo` from round 1.

   A row whose issue is still open stays as it is. The `Round 2` column tells where an earlier session stopped:
   - empty or `todo` → look at it;
   - `wrong` → look at it again once its issue, reopened after round 2, is closed again;
   - `ok` or `not testable` → skip it.
3. Create the workbooks **again**: the old files were written by the old code. Write the new paths into the `Workbook` column, then set `Round 2 workbooks: rebuilt <sha>` in the tracker header. If that mark is there and `<sha>` already contains the merged fixes of these cases, skip this step. If a fix was merged after `<sha>`, rebuild the workbooks of the cases it fixes and update the mark.
4. `ok` → done. Still wrong → comment on the closed issue with what is seen and ask the user whether to reopen it.
5. New findings go into the same epic, and section 6 still holds.
6. The run is finished when no issue of the epic is open and every case that was `wrong` or `todo` in round 1 was looked at again and is `ok`, or `not testable` with a reason. Then update the epic's "Round 2" section and offer the user to close the epic. Never offer it earlier, even if all its issues are closed.

## Lists

A list is worked through one check at a time. Its state is on GitHub (ticked boxes, `Check N:` comments) and in one local note, so a session can be stopped at any time and restarted with the same command. "Per session" holds.

Pick the list and the check first (sections "Picking" and "The decision table"). Section 1, with the way-in test on `demo.twbx`, runs only before the first check of a session that needs Tableau, i.e. one the table says to do. "Nothing left to do", a tick only and posting `got stuck` need only GitHub and the note: no Mac, no screen control, no Tableau.

### Picking

- `next` takes the open issue with the label `tableau-ui-check` with the lowest number that has a check still to do.
- An issue whose title or body is marked untrusted is skipped, however the list was picked: by `next` and by `/tableau_ui_test <issue>`.
- Within an issue, take the lowest check that is still to do.

### Reading the state

- `github_issue_view` with a high `max_lines`, e.g. 2000. The default of 200 cuts the newest comments.
- Find the newest trusted comment whose first line matches `^\**Check N:` (asterisks allowed, the colon kept, so that "Check 1" doesn't match "Check 10"). Ignore untrusted comments. If the note has a `repeat asked` line for this check, the last one names the time of the old result: only a comment with a later time counts. With `old result none`, every comment counts.
- Count the starts of this check in the note since its last `repeat asked` line (from the top if there is none).

### The decision table

`next`, restart, "Nothing left to do" and each check all use this table, so restart needs no logic of its own. A check is "still to do" when its box is unticked and the first row doesn't apply.

| Newest trusted `Check N:` comment since `repeat asked` | Starts in the note since the last `repeat asked` for this check | Action |
|---|---|---|
| `not testable: …` | – | skip; named at the end |
| any other result | – | tick only (doesn't count towards the four) |
| none | 2 or more | post `Check N: not testable: got stuck` with the last step that worked, skip |
| none | 0 or 1 | do the check |

- A start counts unless a `stopped: <why>` line for the same check follows it.
- A start counts only after the way in was tested.

### Per check

1. Note `start`.
2. Make the test file, note `file made` with the commit, open it, look, quit Tableau as in section 4 step 2, note `looked`.
3. Post the result as a comment starting with `Check N:` and naming the commit: `Check N: <what was seen>` (bold allowed), or `Check N: not testable: <reason>`. Note `posted`.
4. Tick the box, unless the result is `not testable: <reason>`. Note `ticked`.

Post and tick before the next check starts, also when several checks share one file. After the last look of the session, tidy up as in section 4 step 4: `status` says `not running`, then `app_release` (section "Stopping").

Each check has its own folder `.scratch/tableau_ui_test/<issue>-<N>/` for the workbook, its backups, the script (`test_*.py`) and the body file. Delete the folder (`delete_directory(..., recursive=True)`) before building and after the check's last step: ticked, or posted if `not testable`. So a file of an aborted start is never reused, and a restarted session also removes the folder of the aborted one. This holds wherever a check ends, also through the decision table: after the "tick only" row (its Ticking step 1 writes `<issue>-<N>/body.md`), after posting `got stuck`, and on the `not testable` skip row, for a `not testable` post that was cut off before the folder was deleted. A file shared by several checks lives in the folder of the first check that uses it; that folder is deleted only after the last check in this session that uses the file is ticked, or posted if `not testable`. The `file made` line in the note stays as history.

### Ticking

Each in a separate step, because the edit replaces the whole text and a check added in between would be lost:

1. `github_issue_view(body_file=".scratch/tableau_ui_test/<issue>-<N>/body.md")`
2. `edit_file`: change `- [ ] N.` to `- [x] N.` in the box outside code blocks only, one line. Put the rest of that line into `old_string`, so the match is unique: the template `- [ ] 10. (for #N) …` in a code block of #241 would otherwise make `edit_file` refuse.
3. `github_issue_edit(body_file=…)`
4. Read the issue again and check the box.

### Local note

`.scratch/logs/tableau_ui_test/checks.md`, one line per event. Each line holds the issue number, the check number and the commit. The order of the lines is enough, so they carry no time.

```
#241 check 10 start f168fd4
#241 check 10 file made f168fd4 .scratch/tableau_ui_test/241-10/demo.twbx
#241 check 10 looked f168fd4
#241 check 10 posted f168fd4
#241 check 10 ticked f168fd4
#241 check 10 repeat asked f168fd4, old result 2026-12-30T10:07:30+00:00
```

The other line is `stopped: <why>`. The time in `repeat asked` is copied from GitHub (section "Repeat").

`save_file` writes the first line, only when `checks.md` doesn't exist yet, because `append_file` fails then. Never use `save_file` on an existing note: all later lines, also in later sessions, are added with `append_file`, so the start history is kept. Every line ends with a line break.

### Stopping

- Stop after four checks, when none is left, or when the user stops it. After four, ask the user to type `/clear` and start again.
- If the user stops, screen control gives no picture, or the screen is locked, note `stopped: <why>`.
- Switching sheets and quitting need an unlocked screen. Wait up to 10 minutes, then note `stopped: screen locked` (not a start) and stop. If the result was already seen, post and tick first. If Tableau can't be quit, call `app_release` anyway and ask the user to quit it. In a test run, note it in the tracker; the row stays `todo`.
- Every stop releases screen control first, if the session took it in section 1: `status` says `not running`, then `app_release`. Then propose an issue for each bug found in the list (section "Bugs and the list"). Only then ask for `/clear` or say "Nothing left to do". A session that keeps the lock blocks every other session on the Mac.
- Restart needs only GitHub and the note, in the same checkout. Don't run the worker in a folder where `/epic_run` runs at the same time.
- Prompts can come back after the user writes something, because `allowed-tools` ends at the user's next message. Say so once at the start.

### Nothing left to do

Say so, and name the `not testable` checks with their reasons. Closing the issue is left to the user.

### Repeat

When the user asks to repeat a check, read the issue and find the newest trusted `Check N:` comment. Note `repeat asked` with the time of that comment, copied as `github_issue_view` shows it: `old result <time>`, or `old result none` if there is no such comment. Never write a time of your own. Then do the check right away. The box is not unticked. Starts are counted only from that line, so a restart during the repeat isn't sent straight to `got stuck`. Only a comment later than the old result counts as the result of the repeat. If the session stops during a repeat, the user asks again.

### Rules

- Open only copies. The one exception is `tests/sample_workbooks/basic/demo.twbx` for the way-in test (section 1, steps 6 and 7): it is quit as in section 4 step 2. Never publish. Never save, unless a check asks for a local save of the copy. Never kill Tableau: quit it through its menu. If Tableau is still open after an aborted check, ask the user to quit it.
- Test files are throwaway, only under `.scratch/`, never committed: copies of sample workbooks or small made-up CSV files. If the server's tools aren't available, a throwaway `test_*.py` in the check's folder (`.scratch/tableau_ui_test/<issue>-<N>/`) with the work inside a `test_` function calls the code in `src/`, run as in "Scratch probes" in `CLAUDE.md`. It sets `state.context.project_dir`, which is empty by default.
- Files from another repo are copied into `.scratch/` with Bash, which asks the user.

### Bugs and the list

- The result comment describes a bug, with the notation in the file: the workbook is deleted. Before the session ends (before asking for `/clear`), propose an issue. If the user agrees, create it (`github_issue_create` keeps its prompt) and link it to the check. Single checks keep their rule in section 5.
- Never remove a check, and never offer to close the list.
- Issues with the label `tableau-ui-check` are never approved for automated planning.

## Driving Tableau

- Use the `app_*` tools: they work in the background. Load their schemas with one ToolSearch call.
- Tableau starts a new copy per file, and computer use reaches only the first one. So always quit before the next file. Never kill the process.
- Switch sheets through the **Window** menu. Background clicks on sheet tabs and filter boxes have no effect, although they are reported as done.
- **Old picture:** a covered window, or one on another desktop, isn't redrawn. Compare the sheet name in the picture with the expected one. Wait and repeat a few times, then ask the user to make the window visible.
- **No picture:** pictures come from screen control only; there is no other picture command. If it gives none, say so and stop.
- **Log before picture:** use `.venv/bin/python tools/tableau_app.py errors --grep "<text>"`; without `--grep` it shows only errors. It has no time filter: check that its first entry is later than the opening. It can say which errors came up and that something was computed, but not on which sheet. It never replaces the picture: charts can be empty without an error text.
- Right-click menus, filter boxes and hover text (tooltips) need `request_full_control`, which the user approves: a background click selects the mark but shows no tooltip. The first click then only brings the window forward. Submenus: open them with the keyboard, then click. Call `release_full_control` right after.
- **Exact zone sizes:** select the zone and read the Layout pane. A dashboard of 1000 px fits only with the side bar hidden (**Window > Show Side Bar**); then click "Layout" in the narrow bar.
- **Scrolling:** `app_scroll` had no effect on a dashboard. Dragging the scroll bar with `app_drag` worked.
- "Unable to complete action" → take a screenshot of the window, it has the details. `tools/tableau_app.py errors` shows the log.
- **Never publish.** "Save to Tableau Public…" and Cmd+S upload the workbook to the internet. The local save is **File > Save**.
- Never close or save the user's own workbooks.
