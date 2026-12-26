# Step 9: Worksheet formatters and the new `tableau_analyze_visuals` reply

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_9.md`). Implement
> step 9 only:
> 1. Write the tests: unit tests of the formatters, and tool tests including the
>    identifier round trips.
> 2. Add the formatters to `worksheet_view.py`; extend the collector only where the
>    formatters need more data.
> 3. Rewrite `_format_visual_analysis` in `tools/analysis_visuals.py`:
>    - without a name: one line per worksheet, one per dashboard (unchanged form) and
>      `N actions: see tableau_list_actions`;
>    - with `worksheet_name`: the details;
>    - with `dashboard_name`: unchanged.
> 4. Update the old Markdown tests, the docstring and `README.md`, and add a row to
>    `tests/tools/test_reply_sizes.py`.
>
> Finish with all checks passing and one commit.

## WHERE

- Modified: `src/tableau_local_mcp/worksheet_view.py`
- Modified: `src/tableau_local_mcp/tools/analysis_visuals.py` (`_analyze_actions` and the
  action Markdown go; the actions are counted only)
- New: `tests/test_worksheet_view.py`, `tests/tools/test_analysis_visuals_compact.py`
- Modified: `tests/tools/test_analysis_visuals.py` and other tests asserting today's
  Markdown (`# Visual Analysis`, `### 📊`, `**Rows:**`, …); `tests/tools/test_reply_sizes.py`;
  `README.md`; the `architecture.md` bullet of `worksheet_view.py` (names the formatters)

## WHAT

```python
# worksheet_view.py
def _split_ref(chain: str) -> tuple[str, str] | None: ...   # "[ds].[inst]" -> ("ds", "[inst]")
def _readable_ref(root, chain, instances, measures: list[str]) -> str: ...
    # SUM(Amount) via _instance_label; Measure Names; Measure Values (SUM(A), row count)
def _short_ref(own_ds: str, chain: str, measures: list[str]) -> str: ...
    # sum:Amount:qk; the long form for a table calculation or another datasource
def _overview_line(root, info: dict[str, Any], instances) -> str: ...
def _detail_block(info: dict[str, Any], measures: list[str]) -> str: ...
```

Collector additions in `_analyze_worksheet`:
- `info["own_ds"]`: the name of `field_uses._sheet_datasource(root, ws)`, or "";
- each reference line keeps its `id`, `axis-column`, `label-type` and `value`;
- filters keep their `column` and `class` only.

## HOW

- A chain's table-calc prefix is the first part before `:` of its instance name, checked
  against `field_refs._TABLE_CALC_PREFIXES`.
- Chains are found in shelf texts with `field_reading._chains(text, formula=False)`.
- `tools/analysis_visuals.py` imports the formatters. Without a name it calls `_fit` with
  `hint="worksheet_name or dashboard_name"`; with `worksheet_name` it calls
  `_fit(blocks, sep="\n\n", hint="worksheet_name")`.

## ALGORITHM

`_short_ref`:
```
parts = _split_ref(chain); None -> chain unchanged
inst = parts[1]; Measure Names -> "Measure Names"; [Multiple Values] -> "Measure Values (<measures>)"
if parts[0] != own_ds or inst's first ':'-part is a table-calc prefix: return chain (long form)
return _unbracket(inst)       # sum:Amount:qk
```

Overview without a name:
```
ws_lines = [_overview_line(...) for each direct worksheet]
db_lines = [_format_dashboard_overview(_read_dashboard(root, db)) for each direct dashboard]
entries = ws_lines + ("\n" + first db line, rest) + ["\n" + f"{n} actions: see tableau_list_actions"] (parts left out when empty)
return _fit(entries, hint="worksheet_name or dashboard_name")
```

## DATA

Overview line: `Sales by Region: Region × SUM(Sales); Bar; color Profit Ratio; filters
Category, Region`.
- The rows labels come before the `×`, the columns labels after it; several fields on a
  shelf are joined with ", ", and an empty shelf leaves out its side and the `×`.
- Marks are joined with "/"; `dual axis` follows when set.
- Each encoding reads `<kind> <labels>`.
- A sheet without a view: `Name: no view`.

Detail block, one `label: value` line each, left out when empty:
```
Sales by Region (datasource Sales)
title: "Sales by Region"
rows: none:Region:nk
columns: sum:Sales:qk
pages: …
marks: Bar, dual axis
totals: Grand Total (Row)
color: sum:Profit:qk, palette tableau10
label: …
explicit colors: #ff0000
filters: none:Category:nk (categorical), Measure Names (categorical)
sorts: none:Region:nk descending by sum:Sales:qk
reference lines: refline0 on sum:Sales:qk, label automatic, value average
formatting: …
```
- A field of another datasource, or a table calculation, keeps its long form
  `[federated.x].[pcto:sum:Amount:qk]`.
- The datasource is shown by its caption (`_ds_label`).
- The detail block shows nothing that is readable today less than today does; only the
  filter values move to `tableau_list_filters`.

## TESTS

`tests/test_worksheet_view.py`:
- `_short_ref` with the sheet's own datasource, another datasource, `pcto:` and
  Measure Names / Multiple Values;
- `_readable_ref`;
- `_overview_line` for a bar sheet, a sheet with Measure Values (the measures are listed)
  and a sheet without a view.

`tests/tools/test_analysis_visuals_compact.py`:
- the overview names every worksheet and dashboard and ends with the action count;
- a story's nested copies are not listed;
- `worksheet_name` gives the details: shelves in short form and reference line ids;
- the identifiers are accepted:
  - the `rows:` value works as input to `tableau_reorder_shelves`;
  - a long `[ds].[pcto:sum:Amount:qk]` and a field of another datasource also work there;
  - the reference line id removes the line in `tableau_remove_reference_line`;
- `dashboard_name` reply unchanged;
- above the stopping point (many worksheets): ends after a complete line with
  `filter by worksheet_name or dashboard_name`.

Add the `tableau_analyze_visuals` row (built workbook with colour encodings) to
`tests/tools/test_reply_sizes.py`.

Slow or integration tests: none.
