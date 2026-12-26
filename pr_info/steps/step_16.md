# Step 16: totals

## LLM prompt

Read `pr_info/steps/summary.md`, then this file. Implement step 16 only: cases and tests first,
then the code, until they and all project checks pass. Make exactly one commit.

## WHERE

- `src/tableau_local_mcp/tools/annotations.py` (`tableau_add_totals`)
- `src/tableau_local_mcp/tools/analysis_visuals.py` (totals reader)
- Tests: `tests/schema_cases/cases_annotations.py`, `tests/tools/test_annotations.py`,
  `tests/tools/test_analysis_visuals.py`, `tests/test_name_lookups.py` (case `totals` keeps
  its reply)

## WHAT

Grand totals are the `total` attribute of the shelves (mapping inferred from `onLeft` /
`onTop`, TK):

| Option | Written |
|---|---|
| `row_totals=True` | `<cols total='true'>` |
| `col_totals=True` | `<rows total='true'>` |
| an option `False` | its attribute removed |

No `<subtotals>` and no `<grand-total>` are written.

## HOW

- `<rows>` / `<cols>` missing → `_insert_in_order(table, tag, _TABLE_ORDER)`.
- Both options false on a sheet without totals changes nothing: reply
  `No grand totals to remove on '…'.` (no store).
- Docstring: sets the `total` attribute of the Columns (row totals) and Rows (column totals)
  shelves.
- `tableau_analyze_visuals`: `Grand Total (Row)` when `cols/@total='true'`,
  `Grand Total (Column)` when `rows/@total='true'`; keep reporting a `<subtotals>` element.

## ALGORITHM

```
for tag, on in (("cols", row_totals), ("rows", col_totals)):
    el = table.find(tag) or (_insert_in_order(table, tag, _TABLE_ORDER) if on else None)
    if el is None: continue
    if on: el.set("total", "true") else: el.attrib.pop("total", None)
if nothing changed: return no-change reply
```

## DATA

Reply as today: `Successfully added Grand Totals to '…'.` with Rows / Cols lines.

## Size

`analysis_visuals.py` is at risk (summary, "600-line limit"). If the totals reader would push
it past 600, the reader goes as a helper (e.g. `_grand_totals(table)`) into `worksheet_xml.py`,
as in step 10, and the step says so. `annotations.py` (490 lines) shrinks in step 15 and stays
below 600; if not, `tableau_add_totals` moves to a new `tools/totals.py`.

## TESTS

- Cases: `row_totals=True` (xpath `//worksheet[@name='Sheet 1']/table/cols[@total='true']`);
  `col_totals=True`; both false after a setup that set both (xpath: no `@total`).
- `test_annotations.py`: both false leaves no empty `<subtotals>`.
- `test_analysis_visuals.py`: both totals are reported.
- `tests/test_name_lookups.py` case `totals` (a `<table />` without shelves) still passes.
- Slow / integration tests: none.
