# Step 11 — LLM test plan and architecture text

## LLM prompt

Read `pr_info/steps/summary.md` and this file. Implement step 11 only: documentation, no
code. Commit once all checks pass.

## WHERE

- `tests/LLM_TEST_PLAN.md`
- `docs/architecture/architecture.md`

## WHAT

`tests/LLM_TEST_PLAN.md`:
- FLD-03: hiding Product, which Sheet 1 uses, is refused and the reply names Sheet 1;
  the aliases are written; Sheet 1 still works.
- SET-05: refused, never two fields `[Region]` (already worded so; check it stays true).
- New cases in the same table format, each with a check that Tableau shows the sheet:
  - a set made with `tableau_add_set` and put on a sheet by a tool (shelf and colour), plus
    a filter on it with In
  - a group made with `tableau_add_group`, used on a sheet and in a filter
  - a bin made with `tableau_add_bin`, used on a sheet
- The tool coverage table lists the new cases under Sets, groups and bins.
- Section "look at in Tableau after the merge": count distinct for a text measure, a sort
  on a set, a sort on a group.

`docs/architecture/architecture.md`, `field_lookup.py` entry:
- the prefix rule (`_measure_prefix`; corrections with `note` and `typed_name`)
- `_check_sheet_fields` (hidden refusal, notes)
- the set and group forms, and the dependency rules of `_add_dependencies`
- `_remove_same_field_filters` reading `none:` as the direct form

Plus: the `formula_text.py` entry names `_is_aggregate`; the `checks/` entry names
`field_form_findings`.

## HOW / ALGORITHM / DATA

None.

## TESTS

- None new. `tests/llm_test_run.py` parses `LLM_TEST_PLAN.md` (tested by
  `tests/test_llm_test_run.py`): case ids and the table format must still pass it. The new
  cases need no "Setup:" (the tools create the set, group and bin); a case that says
  "Setup:" needs its function in `tests/llm_test_setups.py`.
- Slow or integration tests: none.
