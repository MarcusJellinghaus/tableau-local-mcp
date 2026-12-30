# Step 1: Way in, access, load wait, quit and save dialog

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_1.md`) for issue
#257. Edit only `.claude/skills/tableau_ui_test/SKILL.md`. Change sentences, add no section.
Keep the writing style of the file: short, plain sentences. One commit for this step.

## WHERE

`.claude/skills/tableau_ui_test/SKILL.md`: section "1. Get started", section "4. Run" step 2,
section "Lists" > "Per check" step 2, and "Lists" > "Rules", first bullet.

## WHAT

Text edits, no functions.

1. **Section 1, opening line** ("In this order. Stop at the first point that fails…"): add that in
   list mode the list and the check are picked first (section "Lists").
2. **Step 5, list-mode paragraph** (the "one sentence that announces what will happen"): the
   sentence also asks for the preparation of step 4 (charger, `caffeinate`, no full-screen
   window), and the worker goes on without waiting for an answer. In list mode only: a continued
   test run that needs no new workbooks keeps today's sentence. Leave step 4 itself unchanged.
3. **Step 6 (Access):** in every mode, open `tests/sample_workbooks/basic/demo.twbx` once, for this
   step and step 7 (keep the reason: Tableau starts a new copy per file, and screen control reaches
   only the first). Then `request_access` with the bundle id `com.tableausoftware.tableaupublic`,
   because the app's name differs per install. Remove "open the first workbook" and the list-mode-only
   wording. Keep "No check's workbook is opened before its `start` is noted", the approval dialog,
   and the expiry sentence.
4. **Step 7 (Test the way in):** the demo is already open from step 6. Take a picture of the
   Tableau window, check that the **Window** menu responds (the demo has one sheet), quit as in
   section 4 step 2. Keep the sentence on failure.
5. **Section 4 step 2, sub-step 2:** replace "Loading takes 20 to 25 seconds." with: look after
   about 6 seconds; wait longer only if the sheet isn't drawn yet (bigger workbooks took 20 to 25).
   Keep the rest of the sub-step.
6. **Section 4 step 2, sub-step 3:** the menu is **Tableau Public > Quit Tableau Public**. "If a save
   dialog appears, choose \"Don't Save\"." Keep the 7 seconds.
7. **"Per check" step 2:** replace "quit Tableau as in section 4 step 2 (load wait, \"Don't Save\",
   7 seconds before the next file)" with "quit Tableau as in section 4 step 2".
8. **"Rules", first bullet:** the demo exception (section 1, steps 6 and 7) is quit as in section 4
   step 2, instead of "it is quit with \"Don't Save\"".

## HOW

`read_file` the sections, then one `edit_file` per change, with enough surrounding text in
`old_string` to keep each match unique.

## ALGORITHM

```
for each change 1..8:
    read the current sentence
    edit_file(old sentence -> new sentence)
search_files(SKILL.md, "Tableau Public > Quit\*\*|Loading takes|open the first workbook|switch the sheet")
    -> expect no match
search_files(SKILL.md, "Don't Save") -> expect only section 4 step 2
```

## DATA

None. The skill text is the result.

## TESTS

- Test files: none (Markdown only).
- Slow or integration tests: none.
- Check: the two searches in ALGORITHM. If `SKILL.md` doesn't have the sections named in WHERE,
  write one line to `pr_info/.blocked.txt` and stop.
