# Step 22: `tableau_create_worksheet` fixes

## LLM prompt

Read `pr_info/steps/summary.md`, then this file. Implement step 22 only: cases and tests first,
then the code, until they and all project checks pass. Make exactly one commit.

## WHERE

- `src/tableau_local_mcp/tools/worksheets_create.py`
- `src/tableau_local_mcp/worksheet_xml.py` (`_worksheet_window` creates `<windows>` in order)
- Tests: `tests/schema_cases/cases_worksheets.py`, `tests/tools/test_worksheets_create.py`

## WHAT

- `measure_filter`: the pseudo columns get a `datatype`: `[:Measure Names]` →
  `datatype='string'`, `[Multiple Values]` → `datatype='real'`.
- `<worksheets>` missing → `_insert_in_order(root, "worksheets", _WORKBOOK_ORDER)` (before
  `<windows>`).
- `<windows>` missing → `_insert_in_order(root, "windows", _WORKBOOK_ORDER)` inside
  `_worksheet_window` (before `<thumbnails>`); this also serves the other callers.
- Look up `<worksheets>` / `<windows>` as direct children of the root (`root.find("worksheets")`),
  not `.//`.

## HOW

Only the lines named above change; the rest of the tool stays.

## ALGORITHM

```
worksheets = root.find("worksheets") or _insert_in_order(root, "worksheets", _WORKBOOK_ORDER)
worksheets.append(ws)
windows = root.find("windows") or _insert_in_order(root, "windows", _WORKBOOK_ORDER)  # in _worksheet_window
```

## DATA

Reply as today.

## Size

`worksheets_create.py` (542 lines on main; smaller after steps 1 and 3) is at risk (summary,
"600-line limit"). If the step would push it past 600, `tableau_duplicate_worksheet` with its
input model moves to a new `tools/worksheets_duplicate.py` (registered in `server.py`), and the
step says so.

## TESTS

- Cases: create with `measure_filter=['Amount']` (xpath
  `//worksheet[@name='Grid']//column[@name='[:Measure Names]'][@datatype='string']`);
  create in a workbook without `<worksheets>` but with `<windows>` (`prepare` removes the
  worksheets, their windows and the dashboard); create in a workbook without `<windows>` but
  with `<thumbnails>` (`prepare`).
- `test_worksheet_xml.py`: `_worksheet_window` on a root with `<thumbnails>` and no
  `<windows>` puts `<windows>` before `<thumbnails>`.
- `tests/test_round_trips.py` measure-filter tests still pass.
- Slow / integration tests: none.
