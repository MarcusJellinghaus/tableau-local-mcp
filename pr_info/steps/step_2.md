# Step 2: Lists — folder per check, locked screen, bugs

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_2.md`) for issue
#257. Step 1 is already done. Edit only `.claude/skills/tableau_ui_test/SKILL.md`. Change
sentences, add no section. Keep the writing style of the file. One commit for this step.

## WHERE

`.claude/skills/tableau_ui_test/SKILL.md`, section "Lists": "Per check", "Ticking", "Stopping",
"Rules" and "Bugs and the list"; and section "4. Run" step 2 (the locked-screen pointer).

## WHAT

Text edits, no functions.

1. **"Per check", the paragraph after the numbered steps:** add the folder rule, in a few sentences:
   - Each check has its own folder `.scratch/tableau_ui_test/<issue>-<N>/` for the workbook, its
     backups, the script (`test_*.py`) and the body file.
   - The worker deletes the folder (`delete_directory(..., recursive=True)`) before building and
     after the check's last step: ticked, or posted if `not testable`. So a file of an aborted start
     is never reused, and a restarted session also removes the folder of the aborted one. This
     holds wherever a check ends, also through the decision table: after the "tick only" row
     (its Ticking step 1 writes `<issue>-<N>/body.md`), after posting `got stuck`, and on the
     `not testable` skip row, for a `not testable` post that was cut off before the folder was
     deleted.
   - If several checks share a file, delete it after the last check in this session that uses it.
   - The `file made` line in the note stays as history.

   Do not touch section 4 step 4: test runs share it, and their workbooks must stay.
2. **"Ticking" step 1:** the body file becomes
   `.scratch/tableau_ui_test/<issue>-<N>/body.md`.
3. **"Rules", second bullet:** the throwaway script is `test_*.py` in the check's folder
   (`.scratch/tableau_ui_test/<issue>-<N>/`), instead of `.scratch/test_*.py`. Keep the rest.
4. **"Stopping":**
   - In the bullet "If the user stops, or screen control gives no picture, note `stopped: <why>`",
     add the locked screen as a reason.
   - Add one bullet: switching sheets and quitting need an unlocked screen. Wait up to 10 minutes,
     then note `stopped: screen locked` (not a start) and stop. If the result was already seen,
     post and tick first. If Tableau can't be quit, call `app_release` anyway and ask the user to
     quit it. In a test run, note it in the tracker; the row stays `todo`.
   - **Section 4 step 2** (where switching and quitting happen): add one short pointer so test-run
     sessions reach the rule: a locked screen → section "Stopping"; in a test run, note it in the
     tracker and the row stays `todo`. The full rule stays in "Lists > Stopping".
5. **"Bugs and the list", first bullet:** replace "A bug becomes its own issue, linked in the result.
   `github_issue_create` keeps its prompt." with: the result comment describes the bug, with the
   notation in the file, because the workbook is deleted. Before the session ends (before asking
   for `/clear`), propose an issue; if the user agrees, create it (`github_issue_create` keeps its
   prompt) and link it to the check. Single checks keep their rule in section 5.

## HOW

`read_file` the "Lists" section, then one `edit_file` per change, with enough surrounding text in
`old_string` to keep each match unique.

## ALGORITHM

```
for each change 1..5:
    read the current text
    edit_file(old -> new)
search_files(SKILL.md, "<issue>-body\.md|\.scratch/test_\*\.py") -> expect no match
search_files(SKILL.md, "<issue>-<N>/") -> expect "Per check", "Ticking", "Rules"
search_files(SKILL.md, "screen locked") -> expect "Stopping"
search_files(SKILL.md, "locked screen") -> expect section 4 step 2 and "Stopping"
```

## DATA

None. The skill text is the result. The local note format is unchanged; `stopped: screen locked`
is a `stopped: <why>` line.

## TESTS

- Test files: none (Markdown only).
- Slow or integration tests: none.
- Check: the searches in ALGORITHM. If `SKILL.md` doesn't have the sections named in WHERE, write
  one line to `pr_info/.blocked.txt` and stop.
