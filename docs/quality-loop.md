# Quality loop

How we make sure that Tableau shows what the tools report. pytest and the file checks can't prove that: a file can fit the schema and still not open, or open and ignore a setting.

```
1. Find  →  2. Fix  →  3. Check again  →  close the epic
                ↑              |
                └─ still wrong ┘
```

| Step | The user types | Result |
|---|---|---|
| 1. Find | `/tableau_ui_test <run name> <cases>` | Workbooks made by an LLM with the tools, looked at in Tableau. Problems become issues under one epic |
| 2. Fix | `/epic_run <epic number>` | Each issue is analysed, planned, built, reviewed and merged |
| 3. Check again | `/tableau_ui_test <run name> --round 2` | New workbooks from the merged code, looked at again |

- Steps 1 and 3 need a Mac with Tableau Public. Step 2 runs anywhere.
- One bug or feature only: `/tableau_ui_test <issue number>`, without an epic.
- A question that only a look in Tableau can answer: add it as a check to a list (see [Add a check](#add-a-check)). One session works through it with `/tableau_ui_test next`.
- `/epic_run` also works for an epic that didn't come from a test run. The epic needs the label `Epic`, the user as assignee, and linked sub-issues.

## When the epic may be closed

After round 2, not when its last issue is merged. A merged fix has passed the tests and the reviews, but not Tableau.

- Every case that was wrong or not looked at in round 1 is looked at again at least once, with the merged code.
- Cases that were fine in round 1 are not repeated.
- A look before a merge, on the issue's branch, doesn't replace round 2: later merges can change the result.
- A case that is still wrong goes back to step 2.

## Add a check

A check is one question that only a look in Tableau can answer. How the worker processes the list: [`tableau_ui_test`](../.claude/skills/tableau_ui_test/SKILL.md), section "Lists".

- **Where:** an issue with the label `tableau-ui-check`. #241 is the rolling list and stays open. A question belongs there only if the answer decides what is built, or there is no issue for it yet. Otherwise build with the best guess and check it before the merge.
- **Form:** a numbered box outside a code block: `- [ ] 10. (for #N) Test file: … Question: …?`. Numbers go on and are never used twice: the comments with the results refer to them. Raise "Next number" in the issue.
- **Content:** which issue needs the answer, what the test file must contain (a copy of a sample workbook or a small made-up CSV file, and the notation if known), and what must be visible.
- **Results:** a comment per check that starts with `Check N:`. A tick means "looked at", not "ok". `Check N: not testable: <reason>` leaves the box unticked, and `next` passes over it. To repeat a check, ask the worker.
- **Processing an answer:** the session that asked puts the answer into the issue that needs it, then removes the check from the list text. The comments stay.
- Issues with the label `tableau-ui-check` are never approved for automated planning.

## Where things are

| What | Where |
|---|---|
| All cases: the request and what must be right | [`tests/LLM_TEST_PLAN.md`](../tests/LLM_TEST_PLAN.md) |
| Cases open for round 2 | The epic's text, section "Round 2" |
| Results of a run, case by case | `.scratch/logs/tableau_ui_test/<run name>.md`, only on the Mac that ran it |
| Problems and their fixes | The epic's sub-issues |
| Checks that need a look in Tableau | Issues with the label `tableau-ui-check`, e.g. #241 |
| Starts and steps of the checks in lists | `.scratch/logs/tableau_ui_test/checks.md`, only on the Mac that ran them |
| Rules for steps 1 and 3 | [`tableau_ui_test`](../.claude/skills/tableau_ui_test/SKILL.md) |
| Rules for step 2 | [`epic_run`](../.claude/skills/epic_run/SKILL.md) |
