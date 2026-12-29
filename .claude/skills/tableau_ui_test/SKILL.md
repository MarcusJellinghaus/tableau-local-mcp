---
description: Look at workbooks in Tableau Public (macOS) - one check for a bug or feature, or a whole test run with a tracker, issues under an epic, and a second round after the fixes
argument-hint: "<issue number> | <run name> [case IDs | core | all] | <run name> --round 2"
allowed-tools:
  - "Bash(.venv/bin/python tools/tableau_app.py *)"
---

# Tableau UI test

`$ARGUMENTS` picks the mode:

| Mode | Argument | Result |
|---|---|---|
| **Single check** | An issue number | Answer in the chat and as a comment on that issue. No tracker, no epic |
| **Test run** | A run name, e.g. `2027-01-filters`, and the cases | Tracker, issues, one epic |
| **Second round** | The run name and `--round 2` | The open cases of the tracker are looked at again |

A run name that already has a tracker → continue at its first `todo` row. No argument → list the trackers with their open rows and ask.

The cases, their requests and what must be visible are in `tests/LLM_TEST_PLAN.md`. This skill only finds and files problems: no fix in `src/` during a run. The whole loop (find, fix, check again): `docs/quality-loop.md`.

## 1. Get started

In this order. Stop at the first point that fails and tell the user what to do.

1. **Mac with Tableau Public.** `.venv/bin/python tools/tableau_app.py status` must say `not running`. If Tableau runs, ask the user to save their work and quit it.
2. **Computer use is on.** Search the tools for `computer-use`. Nothing found → the user types `/mcp`, picks `computer-use` and enables it. Only one Claude session on the Mac can use it at a time. If another session holds screen control, pass its message on to the user and stop. Never delete the lock.
3. **Current code.** Fetch. The checkout must contain `origin/main`: a run on old code finds bugs that are already fixed.
4. **The user prepares the Mac:** charger plugged in, `caffeinate -d -t 10800` in a separate terminal (3 hours), no window in full-screen mode, part of the Tableau window stays visible.
5. **Ask once, in one message:** the cases, the expected usage, that Tableau will open, and that the user can keep working but must leave its window alone. The runner prints $0.10 to $0.50 per case. With a Claude subscription (`claude auth status` shows `claude.ai`) that is no bill: it counts towards the usage limit. With an API key it is real money.
6. **Access.** After the yes, open the first workbook, then `request_access` for Tableau Public. The user approves in a dialog. Access can expire during a long run → request it again; no answer → stop and note it in the tracker.
7. **Test the way in**, once before the first look of a session: open `tests/sample_workbooks/basic/demo.twbx`, take a picture of the Tableau window, switch the sheet through the **Window** menu, quit. If something fails, say in one sentence what is missing, and stop.

**Per session** (test runs):

- Look directly in the session. No subagents.
- At most four looks per session. Then update the tracker and ask the user to type `/clear` and start again.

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

1. **Create the workbooks:** `.venv/bin/python tests/llm_test_run.py <case IDs>`, at most 20 cases per batch. Don't read the run's `summary.md` in full, it is long: the runner's own output has one line per case. Search it for `Trouble` or read the part of a single case.
2. **Look at one case at a time:**
   1. `.venv/bin/python tools/tableau_app.py open <file>`
   2. Loading takes 20 to 25 seconds. Judge by the drawn sheet: the entry "Opening workbook" can stay in the window list after loading. Take a screenshot and compare it with "must be visible".
   3. Quit through the menu **Tableau Public > Quit**. In the save dialog choose "Don't Save". Wait 7 seconds before the next file: Tableau takes a while to end.
   4. Update the tracker and write one line in the chat.
3. **Something is wrong** → look at the XML and find out which setting Tableau ignores or rejects. If the right notation is unknown, don't guess more than twice: make the thing once in Tableau, save it locally, read the file. Ask the user before that save.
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
2. Bring the tracker up to date, so that a new session can go on from it alone: results, issues, notes, and the `Next:` line.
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

   A row whose issue is still open stays as it is.
3. Create the workbooks **again**. The old files were written by the old code.
4. `ok` → done. Still wrong → comment on the closed issue with what is seen and ask the user whether to reopen it.
5. New findings go into the same epic, and section 6 still holds.
6. The run is finished when no issue of the epic is open and every case that was `wrong` or `todo` in round 1 was looked at again and is `ok`, or `not testable` with a reason. Then update the epic's "Round 2" section and offer the user to close the epic. Never offer it earlier, even if all its issues are closed.

## Driving Tableau

- Use the `app_*` tools: they work in the background. Load their schemas with one ToolSearch call.
- Tableau starts a new copy per file, and computer use reaches only the first one. So always quit before the next file. Never kill the process.
- Switch sheets through the **Window** menu. Background clicks on sheet tabs and filter boxes have no effect, although they are reported as done.
- **Old picture:** a covered window, or one on another desktop, isn't redrawn. Compare the sheet name in the picture with the expected one. Wait and repeat a few times, then ask the user to make the window visible.
- **No picture:** pictures come from screen control only; there is no other picture command. If it gives none, say so and stop.
- **Log before picture:** use `.venv/bin/python tools/tableau_app.py errors --grep "<text>"`; without `--grep` it shows only errors. It has no time filter: check that its first entry is later than the opening. It can say which errors came up and that something was computed, but not on which sheet. It never replaces the picture: charts can be empty without an error text.
- Right-click menus and filter boxes need `request_full_control`, which the user approves. The first click then only brings the window forward. Submenus: open them with the keyboard, then click. Call `release_full_control` right after.
- "Unable to complete action" → take a screenshot of the window, it has the details. `tools/tableau_app.py errors` shows the log.
- **Never publish.** "Save to Tableau Public…" and Cmd+S upload the workbook to the internet. The local save is **File > Save**.
- Never close or save the user's own workbooks.
