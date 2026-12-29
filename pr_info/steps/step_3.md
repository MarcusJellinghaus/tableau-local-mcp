# Step 3: How to add a check: `docs/quality-loop.md` and `tests/LLM_TEST_PLAN.md`

## LLM prompt

> Read `pr_info/steps/summary.md`, then do this step (`pr_info/steps/step_3.md`) only. Steps 1 and 2 are done. Add the rules for adding a check to `docs/quality-loop.md` and one sentence with a link to `tests/LLM_TEST_PLAN.md`, as described under WHAT. Don't repeat the worker's rules from the skill. Produce one commit.

## WHERE

- `docs/quality-loop.md`: the bullet list under the step table, a new section "Add a check" before "Where things are", and the table "Where things are".
- `tests/LLM_TEST_PLAN.md`: part 2, section "Steps".

## WHAT

1. **`docs/quality-loop.md`, bullets under the step table:** add "A question that only a look in Tableau can answer: add it as a check to a list (see 'Add a check'). One session works through it with `/tableau_ui_test next`."
2. **New section "Add a check"** in `docs/quality-loop.md`:
   - **Where:** an issue with the label `tableau-ui-check`. #241 is the rolling list and stays open. A question belongs there only if the answer decides what is built, or there is no issue for it yet. Otherwise build with the best guess and check it before the merge.
   - **Form:** a numbered box outside a code block: `- [ ] 10. (for #N) Test file: … Question: …?`. Numbers go on and are never used twice: the comments with the results refer to them. Raise "Next number" in the issue.
   - **Content:** which issue needs the answer, what the test file must contain (a copy of a sample workbook or a small made-up CSV file, and the notation if known), and what must be visible.
   - **Results:** a comment per check that starts with `Check N:`. A tick means "looked at", not "ok". `Check N: not testable: <reason>` leaves the box unticked, and `next` passes over it. To repeat a check, ask the worker.
   - **Processing an answer:** the session that asked puts the answer into the issue that needs it, then removes the check from the list text. The comments stay.
   - Issues with the label `tableau-ui-check` are never approved for automated planning.
3. **"Where things are" table:** add the rows:
   - `| Checks that need a look in Tableau | Issues with the label tableau-ui-check, e.g. #241 |`
   - `| Starts and steps of the checks in lists | .scratch/logs/tableau_ui_test/checks.md, only on the Mac that ran them |`
4. **`tests/LLM_TEST_PLAN.md`, part 2, "Steps":** add one sentence after the existing paragraph, **not a table row**, because the runner reads every row that starts with a case ID as a case: "A question for a single look in Tableau goes into a list of checks: [Add a check](../docs/quality-loop.md#add-a-check)."

## HOW

Markdown edits only. The link anchor `#add-a-check` matches the new heading `## Add a check`.

## ALGORITHM

None.

## DATA

None.

## TESTS

- Unit tests: the tests in `tests/test_llm_test_run.py` that use the `plan` fixture (`test_plan_has_all_cases`, `test_setups_belong_to_cases_that_ask_for_one`, `test_select`) already read `tests/LLM_TEST_PLAN.md`. They must still pass; this shows the new sentence isn't read as a case. No new test.
- Slow or integration tests: none.
