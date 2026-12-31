# Step 4: Docs and LLM test cases

## LLM prompt

> Read issue #263, `pr_info/steps/summary.md` and `pr_info/steps/step_4.md`. Steps 1-3 are
> done. Implement step 4 only.

## WHERE

`README.md`, `docs/workbook-structure.md`, `tests/LLM_TEST_PLAN.md`,
`tests/llm_test_setups.py`

## WHAT / HOW

- `README.md`, `modify_dashboard_item`: moves, resizes and changes text, link or colour;
  inputs left out stay.
- `docs/workbook-structure.md`:
  - row "Move or resize one item": "Move, resize or change one item", with `text?`, `url?`,
    `font_size?`, `font_color?`, `background_color?`
  - "What has no tool yet", Dashboard: the click link of an image; the background colour of
    worksheets, containers, filter cards and legends
  - delete the bullet saying #245 will change the names
  - "Careful" paragraph: the remove tools for filters, sorts, reference lines and annotations
    remove all only with `remove_all=true` (see `_removal_target` in `models_common.py`)
- `tests/llm_test_setups.py`: `_NOTE_ZONE`, like `_TEXT_ZONE` with the run "Figures in EUR"
  at `fontsize='14'`; `DASH-14` and `DASH-15` use
  `_with(*_dashboards("Overview", height=84000, more_zones=_NOTE_ZONE))`.
- `tests/LLM_TEST_PLAN.md`, level `full`; add both IDs to the "Dashboard content and layout"
  row:

| ID | Request | Check |
|---|---|---|
| DASH-14 | Change the note at the bottom of Overview in demo.twbx to "Figures in USD". Save. | Setup: DASH-01 plus a text zone "Figures in EUR" in 14 pt. The same zone shows the new text, still 14 pt, same place and size; no second text zone |
| DASH-15 | Make the note at the bottom of Overview in demo.twbx red on a light yellow background. Save. | Setup: as in DASH-14. The same zone has the same text, still 14 pt, with a red font and a light yellow background |

## ALGORITHM / DATA

None.

## TESTS

- The existing `tests/test_llm_test_run.py` and `tests/test_workbook_structure.py` cover the
  setups and the tool calls in the docs.
- Slow or integration tests: none.
