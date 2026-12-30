# Step 3: README links to the new page

## LLM prompt

Read `pr_info/steps/summary.md` and this file, then implement step 3: link
`docs/workbook-structure.md` from the README, next to the Scope link and in the `docs/` line
of "Project Structure". Docs only. One commit.

## WHERE

- `README.md`

## WHAT

Precondition: `docs/workbook-structure.md` exists (step 2). If it doesn't, write one line to
`pr_info/.blocked.txt` and stop.

1. Intro, the sentence "What belongs in it: [Scope](docs/scope.md)." gets a second sentence
   after it:

   > How a workbook is built, and which tool changes which part:
   > [Workbook structure](docs/workbook-structure.md).

2. "Project Structure", the `docs/` line becomes:

   ```
   ├── docs/               # Architecture notes, scope page (scope.md), workbook structure (workbook-structure.md), quality loop (quality-loop.md)
   ```

## HOW

Two `edit_file` replacements.

## ALGORITHM

None.

## DATA

None.

## TESTS

- Test files: none (docs only).
- Slow or integration tests: none.
