# Step 5: docs — README, architecture, LLM test plan

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_5.md`) of issue
#116. Steps 1–4 added and finished `tableau_modify_calculated_field`. Only documentation
changes; no tests. One commit.

## WHERE

- `README.md`
- `docs/architecture/architecture.md`
- `tests/LLM_TEST_PLAN.md`

## WHAT

- `README.md`:
  - every "80" tool count → 81: the badge (`Tools-80%20(%2B1%20opt--in)`), "All 80 tools",
    "set of 80 tools", "Full Tool List (80 tools", the project tree comment `# 80 tools`
  - the category row "Calculated Fields": "Add, list, modify, and remove calculated fields
    with Tableau formulas."
  - the tool list under "Calculated Fields & Parameters": after `tableau_add_calculated_field`,
    `- \`tableau_modify_calculated_field\`: Change the formula of an existing calculated field;
    its name, settings and uses stay.`
- `docs/architecture/architecture.md`:
  - "The server has 80 tools" → 81
  - the `formula_fields.py` bullet: add `_is_calculated_field` (a direct column with
    `calculation class='tableau'`) and `_self_reference_chain` (whether a formula leads back
    to a field, through calculated fields, bins, groups, sets and other datasources; one name
    table per datasource, visited fields remembered)
- `tests/LLM_TEST_PLAN.md`:
  - CALC-05 row: clear the last cell (`#116`)
  - remove the row `| #116 | No tool changes the formula of an existing calculated field |`
    under "Waits for"
  - the "Calculated fields" row of the tools table: add `tableau_modify_calculated_field` to
    the tools; CALC-05 is already in its case range

## HOW / ALGORITHM / DATA

Text edits only. Search each file for every `80` that is a tool count before changing it, so
no count is missed and no unrelated number changes.

## TESTS

`tests/test_llm_test_run.py`: `tests/LLM_TEST_PLAN.md` is read by this test file. Clearing
CALC-05's "waits for" cell makes the case runnable, so
`test_setups_belong_to_cases_that_ask_for_one` must pass for it (its setup
`_net_amount_on_sheet` already exists in `tests/llm_test_setups.py`). This step runs that test
file as its check. Slow or integration tests: none.
