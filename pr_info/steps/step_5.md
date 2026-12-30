# Step 5: architecture document and LLM test case WS-14

> **LLM prompt:** Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_5.md`. Steps 1 to 4 are done. Documents and the test setup only. Run the project's checks; all pass. Make exactly one commit.

## WHERE

- `docs/architecture/architecture.md`
- `tests/LLM_TEST_PLAN.md`
- `tests/llm_test_setups.py`

## WHAT

- `docs/architecture/architecture.md`:
  - the `filter_xml.py` entry names `_measure_names_filter` and `_shown_measures` (the filter of a sheet and the measures it shows, used by `tableau_modify_worksheet` and `tableau_set_color_palette`);
  - the `palette_xml.py` entry names `_measure_colors` (one `<map>` per measure in the Measure Names entry of the data source; the other maps and the palette stay) and `_sheets_showing`;
  - the `field_removal` entry says that the `<map>` of a removed field goes;
  - the import list adds `palette_xml` → `filter_xml`.
- `tests/LLM_TEST_PLAN.md`:
  - a new row `WS-14` after WS-13, with the same columns as WS-10. Task: "In demo.twbx, show Amount and Net Amount per region as one stacked bar each, Amount in #4e79a7 and Net Amount in #f28e2b. Save." Checks:
    - setup: field Net Amount;
    - one sheet, mark Bar;
    - `[Multiple Values]` on one shelf and Region on the other;
    - `<color>` on `[:Measure Names]`;
    - the Measure Names filter and `<manual-sort>` with exactly these two measures in the same order;
    - the data source's colour entry for `[:Measure Names]` has one `<map>` per measure with its given colour;
    - nothing new in `<preferences>`.
  - add WS-14 to the tools-table rows "Create, copy, rename, remove sheets" and the row that lists `tableau_set_color_palette`;
  - add to "What must be visible": "`WS-14`: one stacked bar per region, Amount on top in blue, Net Amount below in orange".
- `tests/llm_test_setups.py`: `"WS-14": _with_fields(_NET),` next to WS-13.

## HOW

Follow the wording and form of the neighbouring entries. Change nothing else.

## ALGORITHM

None.

## DATA

None.

## TESTS

- The existing tests of the LLM test run and its setups (`tests/test_llm_test_run.py`) must pass with the new case; add no test.
- Slow or integration tests: none.
