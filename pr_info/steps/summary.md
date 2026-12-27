# Summary: check the workbook after every changing tool, not only its schema (#127)

## Goal

No tool can leave a damaged workbook without a test failing, as far as the checker
(`src/tableau_local_mcp/checks/`) can see the damage. This PR adds regression tests only: on
`main` no changing tool and none of the planned pairs adds a checker finding, so no tool code
changes and no expected failure is needed today.

## Architectural / design changes

All changes are in the tests and one sentence of the architecture doc. No production code changes.

1. **The case test also judges with the checker.**
   `test_modifying_tool_writes_valid_xml` (`tests/schema_cases/test_schema_cases.py`) runs
   `check_root` on the cached tree after the setup and again after the call. `compare(before,
   after)` from `checks/report.py` gives the new findings, ignoring line numbers and counting
   duplicates. The test fails on any new finding, warnings included. The `schema_errors`
   assertion stays. Comparing with the findings before the call keeps the three cases that
   start with findings (`create_worksheet-no_windows`, `duplicate_worksheet-no_window`,
   `create_worksheet-no_worksheets`) passing.

2. **Expected failures of open bugs: one dict, marks on this test only.**
   `CHECKER_BUGS: dict[str, int] = {}` (case id -> open issue number) in
   `test_schema_cases.py`. The parametrisation turns each entry into
   `pytest.param(case, marks=pytest.mark.xfail(strict=True, reason="#N"))`. Because the mark sits
   on this test's parameter, the reply snapshot, reply size and idempotency tests, which loop
   over `CASES` themselves, are not affected. Empty today; a fix of the bug has to remove its
   entry, as strict xfail fails once the case passes.

3. **The sort rule gets cases where it applies.**
   `BASE_TWB` is 26.3 with `<ManifestByVersion />`, so the manifest rule of #176 never applies.
   Two `tableau_add_sort` cases in `cases_filters.py` run on a variant made by `Case.prepare`:
   version 18.1 and no `<ManifestByVersion />`. `tests/conftest.py` `SCHEMA_FILES` gets
   `"18.1": "twb_2026.3.0.xsd"`, the schema the checker already uses for 18.1. New cases change
   `tests/reply_snapshot.json`.

4. **Pairs: sequences of calls with a reason, in their own test file.**
   A pair reuses the existing `Case` type: `setup` holds the earlier calls, the case's own call is
   the last one, `xpath` an optional extra assertion. No new dataclass, no new runner
   (`start_case`, `run_call` already do it). Two lists state the outcome of the last call:
   `SUCCEEDS` and `REFUSED` (raises `ToolFailure`). One parametrised test runs both and asserts
   `check_root(root) == []` on the tree in memory. The pairs stay out of `CASES`, because `CASES`
   also feeds the reply snapshot, the reply size check and the idempotency test, and its test
   requires a successful call that changes the XML.

   Every pair starts from `BASE_TWB`, which has no findings, so an empty list is the assertion
   and no before/after comparison is needed. The checker validates the schema with the same
   XSD, so pairs don't call `schema_errors`.

## Pairs (10)

| Id | Calls | Last call |
|---|---|---|
| `filter-card-remove_filter` | worksheet filter -> dashboard filter -> remove the worksheet filter; xpath: no filter zone left | succeeds |
| `rename_worksheet-remove_worksheet` | rename Sheet 1 -> remove it | succeeds |
| `rename_worksheet-remove_worksheet-action` | same, with a filter action on Dash | succeeds |
| `rename_dashboard-remove_dashboard` | rename Dash -> remove it | succeeds |
| `rename_dashboard-remove_dashboard-action` | same, with a filter action on Dash | succeeds |
| `create_worksheet-create_dashboard_same_name` | worksheet "Overview" -> dashboard "overview" | refused |
| `create_dashboard-create_worksheet_same_name` | dashboard "Overview" -> worksheet "Overview" | refused |
| `calculated_field-on_color-remove` | calculated field -> on color -> remove the field | refused |
| `parameter-in_formula-remove` | parameter -> calculated field using it -> remove the parameter | refused |
| `set-in_formula-remove` | set -> calculated field using it -> remove the set | refused |

5 pairs in `SUCCEEDS`, 5 in `REFUSED`.

No plain "add, then remove" pair: the existing `CASES` (`remove_action-*`,
`remove_worksheet_filter-*`, `remove_sort-*`) already run that sequence, and step 1 makes the
checker judge them.

A set is "used" only through a formula: `tableau_add_encoding` and `tableau_modify_worksheet`
refuse a set.

## Files

Created:
- `tests/schema_cases/test_pair_cases.py`: the pair lists `SUCCEEDS`, `REFUSED` and their test

Modified:
- `tests/schema_cases/test_schema_cases.py`: checker in the case test, `CHECKER_BUGS`
- `tests/conftest.py`: `SCHEMA_FILES["18.1"]`
- `tests/schema_cases/cases_filters.py`: 18.1 variant and two `tableau_add_sort` cases
  (`cases_datasource.py` has 598 lines, so not there)
- `tests/reply_snapshot.json`: regenerated for the new sort cases
- `docs/architecture/architecture.md`: the rule on schema cases names the checker and the pairs

## Steps

1. Case test runs the checker (`step_1.md`)
2. Sort cases on an 18.1 workbook (`step_2.md`)
3. Pair tests (`step_3.md`)

## Out of scope

- Saving: all these tests check the workbook in memory; saving has its own tests.
- What the checker can't see (overlapping zones, zone widths #177); the filter-zone pair asserts
  its zone by xpath instead.
- A rule that every combination of tools is tested.
