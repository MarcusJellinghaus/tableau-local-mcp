# Step 6 — LLM test plan: hovering shows a text field on Tooltip

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_6.md`) only.
Steps 1–5 are done. Docs only; one commit.

## WHERE

- `tests/LLM_TEST_PLAN.md` — section "LOOK: encodings, axes, lines, notes, tooltips, themes"

## WHAT

One new row after the last `LOOK-` row, numbered next (`LOOK-NN`), in the table's format
(`| id | prompt | expected | mode | |`):

- Prompt: a sheet with one text field on Rows; "When I hover over a mark, it should also
  show <another text field>." Save.
- Expected: the other field on Tooltip as `ATTR(<field>)` (`attr:<field>:nk`), not
  `none:`; with a custom tooltip text, its placeholder is the same `attr:` reference;
  `tableau_check_workbook` reports no problem.

Add the new id to the "Notes, titles, tooltips" coverage row if `tableau_add_encoding`
belongs there, else to the row that lists `tableau_add_encoding`.

## HOW / ALGORITHM / DATA

None (documentation).

## TESTS

None. Slow / integration tests: none.
