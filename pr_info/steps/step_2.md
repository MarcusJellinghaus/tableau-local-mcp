# Step 2: the chart of several measures in `tableau_create_worksheet`

> **LLM prompt:** Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_2.md`. Step 1 is done. Write the tests first, then the code. Run the project's checks; all pass. Make exactly one commit.

## WHERE

- `src/tableau_local_mcp/tools/worksheets_create.py`: the `measure_filter` block of `tableau_create_worksheet`, one new helper `_values_shelf`, the `measure_filter` description
- `src/tableau_local_mcp/tools/worksheets_modify.py`: texts only, edited in place; the file must not grow
- `README.md`: the lines of `tableau_create_worksheet` and `tableau_modify_worksheet`

## WHAT

```python
_CHART_MARKS = ("Bar", "Line", "Area")

def _values_shelf(rows: list[dict[str, Any]], cols: list[dict[str, Any]]) -> str:
    """The shelf for Measure Values: 'rows' or 'cols'.

    Infos are those of _resolve_sheet_field; continuous = ci_type 'quantitative'.
    """
```

## HOW

- `chart = bool(measure_filter_refs) and mark_class in _CHART_MARKS`. The existing block stays shared: the dependencies of `[:Measure Names]` and `[Multiple Values]`, the filter, the `<manual-sort>` and the `SortTagCleanup` check. Only these parts branch on `chart`:
  - **mark:** in a chart it isn't forced to Text, and no "replaced mark type" note is added;
  - **Measure Names:** in a chart it isn't appended to `params.cols`; `"[Multiple Values]"` is appended to `params.rows` or `params.cols`, as `_values_shelf` says. `_build_shelf` already joins it with `+` to a continuous field before it and nests it after a dimension;
  - **colour and label:** in a chart, `params.color` becomes `"[:Measure Names]"`, already a key of `resolved`, so the existing colour code writes `<color column="[ds].[:Measure Names]"/>`. A given `color` gets the note `measure_filter replaced color '<color>' with Measure Names.`. `label` isn't forced to Measure Values: what the caller gave is written, nothing else;
  - **other measures:** in a chart, every field of `params.rows` and `params.cols` with `ci_type == "quantitative"` and (`column_elem` role `measure`, or `_is_aggregated_ref(ref)`) is refused before anything is built: `'<field>' is a measure; put every measure into measure_filter.`. The text table still accepts such a field.
- New `measure_filter` description, shorter than today's, for `TOOL_LIST_LIMIT`. Draft: "Measures, in order. Bar, Line or Area: one chart colored by Measure Names, first measure on top of a stacked bar; rows/cols take no other measure. Else a text table."
- Texts of `worksheets_modify.py`, edited in place:
  - the `measure_filter` description: "Measures of a Measure Names table or chart, in order (replaces the list)";
  - the tool description: "change the measures of a table or chart";
  - the `_set_measures` refusal: "Build the sheet with tableau_create_worksheet and measure_filter.";
  - the `mark_type` description adds that Bar doesn't turn a Measure Names table into a chart, so create a new sheet.
- If the tool-list size test still fails after shortening these texts, write one line to `pr_info/.blocked.txt` and stop.

## ALGORITHM

```
_values_shelf(rows, cols):
    last_rows_cont = rows and rows[-1].ci_type == "quantitative"
    last_cols_cont = cols and cols[-1].ci_type == "quantitative"
    if rows and not cols: return "cols"
    if rows and cols and last_rows_cont and not last_cols_cont: return "cols"
    return "rows"
```

## DATA

- Chart replies: `Created worksheet '<name>'.`, plus the colour note and the existing notes (mark type, label of a Pie and so on), where they apply.
- The text-table reply for Bar disappears; Square and the other mark types keep their note.

## TESTS

- New `tests/tools/test_measure_chart.py` (workbook: `write_twb(BASE_TWB)`; measures Amount and Profit Ratio):
  - **notation**, for Bar, Line and Area:
    - mark class;
    - exactly one pane with `<color column="[federated.sales].[:Measure Names]"/>` and no `text` encoding;
    - the filter members and `<manual-sort>` buckets in the given order;
    - the exact `<rows>`/`<cols>` text.
  - **shelf rule**, parametrised, with the exact shelf texts:
    - no fields → Rows;
    - only `cols` → Rows;
    - only `rows` → Columns;
    - both, last field on Rows a dimension → Rows, nested after it;
    - last on Rows continuous (`tmn:Order Date:qk`) and last on Columns not → Columns;
    - both continuous → Rows, `(… + [federated.sales].[Multiple Values])`.
  - **refused** on Rows or Columns: `Amount`, `none:Amount:qk`, `cnt:Region:qk`. **Allowed**: `tmn:Order Date:qk`, `sum:Amount:ok`, and a continuous number dimension (add a column with role dimension and type quantitative to a copy of `BASE_TWB` local to `test_measure_chart.py`; the shared `BASE_TWB` stays unchanged, so other tests and snapshots don't change).
  - The text table still accepts `Amount` on Rows.
  - **colour and label:** a given `color` is replaced and the reply has the note; a given `label` is written; without `label` there is no text encoding.
  - **modify:** `tableau_modify_worksheet` with `measure_filter` on the chart replaces the filter and the sort; shelves and colour stay.
- `tests/tools/test_worksheets_create.py`:
  - `test_measure_filter_writes_text_mark`: drop the `bar` case; keep `square` for the note;
  - `test_measure_filter_notes_are_a_normal_reply`: use `mark_type="Square"`.
- `tests/schema_cases/reply_cases_worksheets.py`: `create_worksheet-measure_filter_replaced` uses Square; add a case `create_worksheet-measure_chart` with Bar and `color` given.
- `tests/schema_cases/cases_worksheets.py`: a schema case for the Bar chart.
- Regenerate `tests/reply_snapshot.json` (`UPDATE_REPLY_SNAPSHOT=1`) and the tool snapshots (`UPDATE_TOOL_SNAPSHOT=1`), review the diffs, then rerun without the variables.
- Slow or integration tests: none.
