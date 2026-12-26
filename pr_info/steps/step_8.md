# Step 8: LLM test plan: PAR-05 runs, SET-08 covers a set in use

## LLM prompt

Read `pr_info/steps/summary.md` and this file, then implement step 8 only. One commit for the
step. No source code changes.

## WHERE

- `tests/LLM_TEST_PLAN.md`
- `tests/llm_test_setups.py`

## WHAT

- PAR-05: empty its "Waits for" cell (it names #78, merged). Leave PAR-01 to PAR-04 as they
  are: the issue asks only for PAR-05.
- New `BEFORE["PAR-05"]`: `_threshold_in_use(folder)` adds the parameter Threshold as in
  PAR-01 (range 0 to 2000, step 100, value 500) and the boolean field "Big Order" =
  `[Amount] > [Parameters].[Parameter 1]`. `demo.twbx` has no Parameters datasource
  (checked: `demo.twb` has no `name='Parameters'`; its first datasource is
  `federated.07fu49913oy1311csguh715cu05l`). So the setup always adds
  `<datasource hasconnection='false' inline='true' name='Parameters'>` with the Threshold
  column as the first child of the top-level `<datasources>`, before that datasource. A
  plain replacement of `<datasources>` would also hit every sheet's `<view><datasources>`
  (`_edit` replaces every match), so the `_edit` replacement is anchored on the opening tag
  of the first top-level datasource: the old text is `<datasources>` followed by the start
  of `<datasource … name='federated.07fu49913oy1311csguh715cu05l'`, exactly as `demo.twb`
  writes it, which occurs once. If that text occurs more than once, use `_rewrite` with
  `str.replace(old, new, 1)` instead.
- New row SET-08 after SET-07, level `full`, empty "Waits for":
  `Delete the set Core markets from demo.twbx and save.` Check: `Setup: the set Core markets
  of SET-07, used on Sheet 1. The tester learns of the use first. The saved file has no
  reference to a missing set`.
- `BEFORE["SET-08"] = _set_on_sheet` (the SET-07 setup).
- Coverage table: add SET-08 to the "Sets" row and to the "Use of a field" row.

## HOW

Use the existing helpers `_edit`, `_fields` and `_field` in `llm_test_setups.py`; the XML is
written by hand, as the module docstring requires.

## DATA

`BEFORE: dict[str, Callable[[Path], None]]` gets two entries.

## TESTS

- `tests/test_llm_test_run.py` already checks that every setup belongs to a "Setup:" case,
  that no runnable case is refused for a missing setup, and that each prepared workbook is
  valid (`test_prepared_workbook_is_valid`). Both new setups go through these tests.
- Slow or integration tests: the LLM test run itself (CALC-06, PAR-05, FLOW-07, SET-08); it
  is run by hand, not in this step.
