# Step 2 — `tableau_create_worksheet` shows the labels it writes

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_2.md` only. Step 1
> (`_set_mark_labels` in `worksheet_xml.py`) is done. Write the tests first, then the change,
> and make the project's checks pass. One commit.

## Precondition

`_set_mark_labels` exists in `src/tableau_local_mcp/worksheet_xml.py`. If not, write one line to
`pr_info/.blocked.txt` and stop.

## WHERE

- `src/tableau_local_mcp/tools/worksheets_create.py` — `tableau_create_worksheet`, the
  `# <encodings>` block
- `tests/tools/test_worksheets_create.py`

## WHAT

No new function. `tableau_create_worksheet` calls `_set_mark_labels(pane, True)` when it writes
the `<text>` encoding.

## HOW

- Add `_set_mark_labels` to the existing `from tableau_local_mcp.worksheet_xml import (...)`.
- Call it after the whole `<encodings>` block, so the pane's `<style>` follows `<encodings>`.
- `measure_filter` needs no extra code: it sets `params.label = "[Multiple Values]"` before this
  block, so the same branch writes `<text>` and the setting.

## ALGORITHM

```
label_written = bool(params.label and params.label in resolved)
if label_written: write <text column=…> (as today)
… other encodings as today …
if label_written: _set_mark_labels(pane, True)
```

## DATA

Reply text unchanged.

## TESTS

`tests/tools/test_worksheets_create.py`, with the existing `sheet_workbook` fixture (or
`write_twb(BASE_TWB)`) and `CreateWorksheetInput`:

- Parametrized over `mark_type` `"Bar"` and `"Line"` with `label="Amount"`: the new sheet's
  `table/panes/pane` has `style` as its last child, and its
  `style/style-rule[@element='mark']/format` as `(attr, value)` pairs are exactly
  `[("mark-labels-show", "true")]`.
- Without `label`: the pane has no `style` child.
- `measure_filter=["Amount"]`: the pane has `encodings/text` with column ending in
  `[Multiple Values]` and exactly `[("mark-labels-show", "true")]`.

Slow or integration tests: none. `test_create_worksheet_measure_filter_round_trip` in
`tests/test_round_trips.py` and the schema cases in `tests/schema_cases/cases_worksheets.py`
cover the saved file and must keep passing.
