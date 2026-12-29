# Step 1: Rules for all modes in `tableau_ui_test`

## LLM prompt

> Read `pr_info/steps/summary.md`, then do this step (`pr_info/steps/step_1.md`) only. Change `.claude/skills/tableau_ui_test/SKILL.md` as described under WHAT. Don't add list mode yet: that is step 2. Keep the skill's style: short sentences, no filler. Produce one commit.

## WHERE

`.claude/skills/tableau_ui_test/SKILL.md`: sections "1. Get started", "3. Tracker", "4. Run", "5. Issues", "6. Take stock" and "Driving Tableau".

## WHAT

Changes that hold for every mode, independent of lists:

1. **Section 1, step 2 (computer use):** add the lock rule: "If another session holds screen control, pass its message on to the user and stop. Never delete the lock."
2. **Section 1, step 4:** "no terminal in full-screen mode" → "no window in full-screen mode".
3. **Section 1, step 7:** rename it to "Test the way in". It runs once before the first look of a session: open `tests/sample_workbooks/basic/demo.twbx`, take a picture of the Tableau window, switch the sheet through the **Window** menu, quit. Add: "If something fails, say in one sentence what is missing, and stop."
4. **New short paragraph "Per session"** before section 2, for test runs (step 2 adds lists):
   - Look directly in the session. No subagents.
   - At most four looks per session. Then update the tracker and ask the user to type `/clear` and start again.
5. **Section 3, tracker header:** add `Cases since the last stock-taking: 7 of 20`, next to `New issues since the last stock-taking`. Replace "after every case, or after every subagent" with "after every case".
6. **Section 4, step 2:** delete the paragraph "Use a subagent for this step …" and its sub-bullets.
7. **Section 5, "Take stock" bullet:** "after 10 new issues or 20 cases looked at, counted across sessions with the tracker header, whichever comes first".
8. **Section 6, step 4, "Fewer":** "the user types `/compact` or `/clear`" → "the user types `/clear`".
9. **Driving Tableau:** add three bullets, and change the existing bullet "A fully covered window …" into the first one:
   - **Old picture:** a covered window, or one on another desktop, isn't redrawn. Compare the sheet name in the picture with the expected one. Wait and repeat a few times, then ask the user to make the window visible.
   - **No picture:** pictures come from screen control only; there is no other picture command. If it gives none, say so and stop.
   - **Log before picture:** use `.venv/bin/python tools/tableau_app.py errors --grep "<text>"`; without `--grep` it shows only errors. It has no time filter: check that its first entry is later than the opening. It can say which errors came up and that something was computed, but not on which sheet. It never replaces the picture: charts can be empty without an error text.

## HOW

Markdown edits only. The frontmatter is not touched in this step.

## ALGORITHM

None.

## DATA

The tracker header line from point 5:

```
Epic: #N | New issues since the last stock-taking: 4 of 10 | Cases since the last stock-taking: 7 of 20 | Code: <sha> | Tableau: <version>
```

## TESTS

- Unit tests: none. No code changes, and no test reads `SKILL.md`.
- Slow or integration tests: none.
