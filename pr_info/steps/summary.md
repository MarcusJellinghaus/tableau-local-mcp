# Summary: /tableau_ui_test — correct the small mistakes found in the first real run (#257)

## Goal

The first real run of `/tableau_ui_test next` on 2026-12-30 (comment in #242) worked, but some
sentences of `.claude/skills/tableau_ui_test/SKILL.md` are wrong, unclear or missing. This change
corrects them. Text only, one file, no new sections.

## Architectural / design changes

There is no code change. The skill is the "architecture" here, and its behaviour changes as follows:

- **One way in for every mode.** Section 1 steps 6 and 7 always use
  `tests/sample_workbooks/basic/demo.twbx`. Today the non-list modes open the first workbook in
  step 6 and the demo in step 7, which Tableau refuses while it runs. Access is requested by the
  bundle id `com.tableausoftware.tableaupublic`, because the app's name differs per install. The
  way-in test only checks that the **Window** menu responds: the demo has one sheet.
- **One place for the quit rule.** Section 4 step 2 holds the load wait (about 6 seconds, longer
  only if the sheet isn't drawn yet), the menu entry **Tableau Public > Quit Tableau Public**, and
  "if a save dialog appears, choose Don't Save". "Per check" and "Rules" only point there.
- **One folder per check.** `.scratch/tableau_ui_test/<issue>-<N>/` holds the workbook, its
  backups, the `test_*.py` script and the body file. The worker deletes it before building and
  after the check's last step. So an aborted start is never reused, and a restart cleans it up.
  The rule lives in "Per check", not in section 4 step 4, because test-run workbooks must stay.
- **A locked screen is a stop reason.** Wait up to 10 minutes, then `stopped: screen locked`
  (not a start). The full rule is in "Stopping". Section 4 step 2 has a short pointer to it that
  covers the test-run case: note it in the tracker, the row stays `todo`.
- **Bugs in a list are proposed, not filed at once.** The result comment describes the bug with
  the notation in the file. Before the session ends, the worker proposes an issue; if the user
  agrees, it links to the check. Single checks keep their own rule (section 5).
- **"Driving Tableau" learns three facts:** hover text needs `request_full_control`; exact zone
  sizes come from the Layout pane (side bar hidden for a 1000 px dashboard); `app_drag` on the
  scroll bar works where `app_scroll` doesn't.

All other decisions of #242 stay.

## Files

| File | Action |
|---|---|
| `.claude/skills/tableau_ui_test/SKILL.md` | Modified (all steps) |

No files are created. `docs/quality-loop.md` and `tests/LLM_TEST_PLAN.md` stay unchanged (issue
constraint; a search found none of the changed phrases there).

## Steps

1. Section 1 and section 4 step 2: way in, access, load wait, quit and save dialog (including the
   pointers in "Per check" and "Rules").
2. Section "Lists": folder per check, body file and script paths, locked screen, bugs.
3. Section "Driving Tableau": hover text, Layout pane, scrolling.

## Tests

Markdown only: no unit tests apply, and no slow or integration tests exercise this file. Each
step checks its own text with `search_files` for leftover old wording. The issue requires no look
in Tableau before the merge.
