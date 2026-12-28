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
- `/epic_run` also works for an epic that didn't come from a test run. The epic needs the label `Epic`, the user as assignee, and linked sub-issues.

## When the epic may be closed

After round 2, not when its last issue is merged. A merged fix has passed the tests and the reviews, but not Tableau.

- Every case that was wrong or not looked at in round 1 is looked at again at least once, with the merged code.
- Cases that were fine in round 1 are not repeated.
- A look before a merge, on the issue's branch, doesn't replace round 2: later merges can change the result.
- A case that is still wrong goes back to step 2.

## Where things are

| What | Where |
|---|---|
| All cases: the request and what must be right | [`tests/LLM_TEST_PLAN.md`](../tests/LLM_TEST_PLAN.md) |
| Cases open for round 2 | The epic's text, section "Round 2" |
| Results of a run, case by case | `.scratch/logs/tableau_ui_test/<run name>.md`, only on the Mac that ran it |
| Problems and their fixes | The epic's sub-issues |
| Rules for steps 1 and 3 | [`tableau_ui_test`](../.claude/skills/tableau_ui_test/SKILL.md) |
| Rules for step 2 | [`epic_run`](../.claude/skills/epic_run/SKILL.md) |
