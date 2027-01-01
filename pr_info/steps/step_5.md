# Step 5 — Docs and LLM test cases

## LLM prompt

> Read `pr_info/steps/summary.md`, `pr_info/steps/step_5.md` and issue #266 ("Docs",
> "Tests"). Implement step 5 only. Keep the project's checks passing.

## WHERE

- `README.md`, `docs/workbook-structure.md`
- `tests/LLM_TEST_PLAN.md`, `tests/llm_test_setups.py`, `tests/llm_test_sheets.py`

## WHAT

- README: the `add_action` and `add_worksheet_filter` lines.
- `workbook-structure.md`: rows Worksheet filter and Action (new inputs); "What has no tool
  yet": shared filters only for lists of values of one data source; actions only set actions
  remain; "Sources": go-to-sheet, parameter actions and shared filters also seen in a
  hand-made workbook.
- LLM cases (level `full`, Check starts with "Setup:"):

| ID | Request | Check |
|---|---|---|
| DASH-16 | When I click a region on Overview in demo.twbx, open the dashboard Details. Save. | Setup: DASH-09 plus a dashboard Details. One `nav-action` on select from Regions with `sheet` = Details |
| DASH-17 | When I click a region on Overview in demo.twbx, put that region into the parameter p Region. Save. | Setup: DASH-09 plus a text parameter p Region. One `edit-parameter-action` from Regions, source field Region, target that parameter |
| FILT-10 | One Region filter for both charts on Overview in demo.twbx, showing only West and North. Save. | Setup: as DASH-09. Both sheets have the same filter with the same `filter-group`; a filter card of it on Overview |

- Coverage table: Actions row + DASH-16, DASH-17; Worksheet filters row + FILT-10.

## HOW

- Setups in `BEFORE`, built from `_REGIONS`, `_dashboards`, `_REGIONS_ZONE`. Add the string
  parameter next to `THRESHOLD` in `llm_test_sheets.py`.
- `llm_test_setups.py` must stay ≤600 lines.

## ALGORITHM / DATA

None.

## TESTS

- `tests/test_llm_test_run.py` (existing: every setup yields a valid workbook).
- `tests/test_workbook_structure.py` (existing: documented calls match the tools).
- Slow or integration tests: none.
