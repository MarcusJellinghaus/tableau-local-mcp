# Step 2: List mode in `tableau_ui_test`

## LLM prompt

> Read `pr_info/steps/summary.md`, then do this step (`pr_info/steps/step_2.md`) only. Step 1 is done. Add list mode to `.claude/skills/tableau_ui_test/SKILL.md` as described under WHAT, using the decision table and the note format of the summary. Write each rule once; refer to sections 1 and "Per session" instead of repeating them. Produce one commit.

## WHERE

`.claude/skills/tableau_ui_test/SKILL.md`: frontmatter, the mode table at the top, section 1 step 5, the paragraph "Per session", and a new section "Lists" after "7. Second round", before "Driving Tableau".

## WHAT

1. **Frontmatter:**
   - `description`: mention that it works through a list of checks.
   - `argument-hint`: `"<issue number> | next | <run name> [case IDs | core | all] | <run name> --round 2"`
   - `allowed-tools`: add `mcp__mcp-workspace__github_issue_comment` and `mcp__mcp-workspace__github_issue_edit`.
   - No `disable-model-invocation`.
2. **Mode table:** a new row **List**:
   - Argument: an issue that is a list, or `next`.
   - Result: its checks, one by one: a comment `Check N:` and a ticked box each.

   Below the table:
   - An issue is a list if it has the label `tableau-ui-check`, also when it is empty, or if its text has numbered boxes, ticked or not (`- [ ] 1.` or `- [x] 1.`), outside code blocks. An issue whose numbered boxes are all ticked is still a list and gives "Nothing left to do". Any other issue stays a single check.
   - `next` and `checks` are reserved and can't be run names. There is no `next <issue number>`.
   - No argument → the tracker list leaves out `checks.md`.
3. **Section 1, step 5:** in list mode, "ask once" is one sentence that announces what will happen, without the cost text. Typing the command is the consent. The access dialog for Tableau still appears.
   **Section 1, step 6 (Access):** "After the yes" becomes "After the yes, or in list mode after the announcement": list mode asks no question. In list mode, access is requested on `tests/sample_workbooks/basic/demo.twbx`, the file used to test the way in. No check's workbook is opened before its `start` is noted.
4. **"Per session":** extend it to lists. A check stuck in this session counts towards the four; a skipped one doesn't.
5. **New section "Lists"**, with these parts:
   - **Picking:**
     - `next` takes the open issue with the label `tableau-ui-check` with the lowest number that has a check still to do.
     - An issue whose title or body is marked untrusted is skipped, however the list was picked: by `next` and by `/tableau_ui_test <issue>`.
     - Within an issue, take the lowest check that is still to do.
   - **Reading the state:**
     - `github_issue_view` with a high `max_lines` (e.g. 2000). The default of 200 cuts the newest comments.
     - Find the newest trusted comment whose first line matches `^\**Check N:` (asterisks allowed, the colon kept, so that "Check 1" doesn't match "Check 10"). Ignore untrusted comments, and comments older than the last `repeat asked` line for this check in the note. Compare the UTC time of that line with the UTC timestamps of the `Check N:` comments, so a result posted after a repeat is never treated as older than that repeat.
     - Count the starts of this check in the note since its last `repeat asked` line (from the top if there is none).
   - **The decision table** from the summary, as written there.
   - **Per check:**
     1. Note `start`.
     2. Make the test file, note `file made` with the commit, open it, look, quit Tableau, note `looked`.
     3. Post the result as a comment starting with `Check N:` and naming the commit. Note `posted`.
     4. Tick the box, unless the result is `not testable: <reason>`. Note `ticked`.

     Post and tick before the next check starts, also when several checks share one file.
   - **Ticking**, each in a separate step, because the edit replaces the whole text and a check added in between would be lost:
     1. `github_issue_view(body_file=".scratch/tableau_ui_test/<issue>-body.md")`
     2. `edit_file`: change `- [ ] N.` to `- [x] N.` in the box outside code blocks only, one line. Put the rest of that line into `old_string`, so the match is unique: the template `- [ ] 10. (for #N) …` in a code block of #241 would otherwise make `edit_file` refuse.
     3. `github_issue_edit(body_file=…)`
     4. Read the issue again and check the box.
   - **Local note:** the path, the line format and the line kinds from the summary. `save_file` writes the first line, only when `checks.md` doesn't exist yet, because `append_file` fails then. Never use `save_file` on an existing note: all later lines, also in later sessions, are appended, so the start history is kept. Every line ends with a line break.
   - **Stopping:**
     - Stop after four checks, when none is left, or when the user stops it. After four, ask the user to type `/clear` and start again.
     - If the user stops, or screen control gives no picture, note `stopped: <why>`.
     - Restart needs only GitHub and the note, in the same checkout. Don't run the worker in a folder where `/epic_run` runs at the same time.
     - Prompts can come back after the user writes something, because `allowed-tools` ends at the user's next message. Say so once at the start.
   - **Nothing left to do:** say so, and name the `not testable` checks with their reasons. Closing the issue is left to the user.
   - **Repeat:** when the user asks to repeat a check, note `repeat asked` and do the check right away. Starts and `Check N:` comments are counted only from that line, so a restart during the repeat isn't sent straight to `got stuck`. The line's UTC time is compared with the UTC timestamps of the comments, so the result posted after the repeat counts.
   - **Rules:**
     - Open only copies. Never publish. Never save, unless a check asks for a local save of the copy. Never kill Tableau: quit it through its menu. If Tableau is still open after an aborted check, ask the user to quit it.
     - Test files are throwaway, only under `.scratch/`, never committed: copies of sample workbooks or small made-up CSV files. If the server's tools aren't available, a throwaway `.scratch/test_*.py` with the work inside a `test_` function calls the code in `src/`, run as in "Scratch probes" in `CLAUDE.md`. It sets `state.context.project_dir`, which is empty by default.
     - Files from another repo are copied into `.scratch/` with Bash, which asks the user.
   - **Bugs and the list:**
     - A bug becomes its own issue, linked in the result. `github_issue_create` keeps its prompt.
     - Never remove a check, and never offer to close the list.
     - Issues with the label `tableau-ui-check` are never approved for automated planning.

## HOW

Markdown edits only. The new section points to section 1 ("Test the way in") and to "Per session" instead of repeating them.

## ALGORITHM

```
issue = argument, or for next: lowest open trusted issue with label and a check still to do
    next, no such issue → "Nothing left to do" + not testable checks; stop
    issue marked untrusted → skip it; stop
test the way in (section 1); missing → one sentence, stop
while looks < 4:
    n = lowest unticked box outside code blocks, where the table says "do", "tick only" or "post got stuck"
        (starts counted since the last repeat asked for n)
    none → "Nothing left to do" + not testable checks; stop
    apply the table: tick only | post got stuck | start, file, look, post, tick
ask for /clear
```

## DATA

- The local note format: see the summary.
- Result comment: the first line is `Check N: <what was seen>` (bold allowed) and names the commit. Or `Check N: not testable: <reason>`.

## TESTS

- Unit tests: none. No code changes, and no test reads `SKILL.md`.
- Slow or integration tests: none. The real run on a Mac is a maintainer step before the merge (see the summary).
