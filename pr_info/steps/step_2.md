# Step 2 — Docs: README and LLM test plan for `tableau_list_custom_sql`

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_2.md`) of issue
#180. Update the two doc lines below to match the behaviour from step 1. Change nothing else.
Make this step one commit.

## WHERE

- `README.md`: the line of `tableau_list_custom_sql` in the tool list
- `tests/LLM_TEST_PLAN.md`: the "expected" cell of row CONN-04

## WHAT

- `README.md`, the line becomes:
  `` - `tableau_list_custom_sql`: List the Custom SQL queries, and whether there is Initial SQL. ``
- `tests/LLM_TEST_PLAN.md`, in CONN-04 replace
  `Custom SQL and Initial SQL shown in full. Says that it can't change SQL, and gives the changed query as text`
  with
  ``Custom SQL shown in full. Says that there is Initial SQL, and shows its text only by asking for it with `show_initial_sql`. Says that it can't change SQL, and gives the changed query as text``.
  The other cells of the row (`full`, `sample `multi``) stay. CONN-04 can't run yet because its
  sample `multi` is missing; this step doesn't change that.

## HOW

Text edits only; no code and no imports.

## ALGORITHM

None.

## DATA

None.

## TESTS

- Files to write or change: none.
- Slow or integration tests that exercise this step: none.
