# Step 9: Worksheet formatters in `worksheet_view.py`

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_9.md`). Implement
> step 9 only:
> 1. Write the unit tests of the formatters in `tests/test_worksheet_view.py`.
> 2. Add the formatters to `worksheet_view.py`, and add to the collector only the data
>    they need. Existing keys of the collector's dict stay, so today's
>    `tableau_analyze_visuals` reply is unchanged.
> 3. Name the formatters in the `architecture.md` bullet of `worksheet_view.py`.
>
> No tool changes yet: step 10 switches `tableau_analyze_visuals` over. Finish with all
> checks passing and one commit.

## WHERE

- Modified: `src/tableau_local_mcp/worksheet_view.py`
- New: `tests/test_worksheet_view.py`
- Modified: `docs/architecture/architecture.md` (the bullet of `worksheet_view.py` names
  the formatters)

## WHAT

```python
# worksheet_view.py
def _split_ref(chain: str) -> tuple[str, str] | None: ...   # "[ds].[inst]" -> ("ds", "[inst]")
def _readable_ref(root, chain, instances, measures: list[str]) -> str: ...
    # SUM(Amount) via _instance_label; Measure Names; Measure Values (SUM(A), row count)
def _short_ref(own_ds: str, chain: str, measures: list[str]) -> str: ...
    # sum:Amount:qk; the long form for a table calculation or another datasource
def _overview_line(root, info: dict[str, Any], instances) -> str: ...
def _detail_block(root, info: dict[str, Any], measures: list[str]) -> str: ...
```

Collector additions in `_analyze_worksheet` (new keys only):
- `info["own_ds"]`: the name of `field_uses._sheet_datasource(root, ws)`, or "";
- `info["ref_lines"]`: one dict per reference line with its `id`, `axis-column`,
  `label-type` and `value`.

The existing keys (`datasources`, `reference_lines`, the filter members) stay until step
10 removes the old formatter.

## HOW

- A chain's table-calc prefix is the first part before `:` of its instance name, checked
  against `field_refs._TABLE_CALC_PREFIXES`.
- Chains are found in shelf texts with `field_reading._chains(text, formula=False)`.
- Shelf structure in the details: the `rows:` and `columns:` lines are the stored shelf
  text with each chain replaced by its `_short_ref` form (`str.replace` per chain found
  by `_chains`). Everything between the chains stays as stored: nesting ` / `, crossing
  ` * ` and the parentheses of blended axes. The overview line uses the same
  replacement with `_readable_ref`.
- Every name joined into a list (shelf, encoding and filter fields in the overview; the
  datasource captions of the header) goes through `reply_stop._quoted`, so a name
  holding a comma stands in quotes.
- Datasource captions come from `xml_helpers._ds_label`.

## ALGORITHM

`_short_ref`:
```
parts = _split_ref(chain); None -> chain unchanged
inst = parts[1]; Measure Names -> "Measure Names"; [Multiple Values] -> "Measure Values (<measures>)"
if parts[0] != own_ds or inst's first ':'-part is a table-calc prefix: return chain (long form)
return _unbracket(inst)       # sum:Amount:qk
```

Detail header:
```
deps = info["datasources"] (every datasource the sheet depends on, as today), own_ds first, duplicates dropped
captions = [_ds_label(ds) for ds in deps]; a name without a top-level datasource stays as it is
header = f"{name} (datasource {captions[0]})" or f"{name} (datasources {', '.join(captions)})"
```

## DATA

Overview line: `Sales by Region: Region × SUM(Sales); Bar; color Profit Ratio; filters
Category, Region`.
- The rows labels come before the `×`, the columns labels after it; each shelf keeps
  its stored structure (see HOW), and an empty shelf leaves out its side and the `×`.
- Encoding and filter fields are joined with ", ", each through `_quoted`:
  `filters "Sales, net", Region`.
- Marks are joined with "/"; `dual axis` follows when set.
- Each encoding reads `<kind> <labels>`.
- A sheet without a view: `Name: no view`.

Detail block, one `label: value` line each, left out when empty:
```
Sales by Region (datasources Sales, Returns)
title: "Sales by Region"
rows: (none:Category:nk / none:Region:nk)
columns: (sum:Sales:qk * sum:Profit:qk)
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
- The header lists every datasource the sheet depends on, by caption, its own first;
  `datasource` for one, `datasources` for several.
- A field of another datasource, or a table calculation, keeps its long form
  `[federated.x].[pcto:sum:Amount:qk]`.
- The detail block shows nothing that is readable today less than today does; only the
  filter values move to `tableau_list_filters`.

## TESTS

`tests/test_worksheet_view.py`:
- `_short_ref` with the sheet's own datasource, another datasource, `pcto:` and
  Measure Names / Multiple Values;
- `_readable_ref`;
- `_overview_line` for a bar sheet, a sheet with Measure Values (the measures are listed)
  and a sheet without a view;
- `_detail_block`: shelves in short form, reference line ids, filters with field and kind
  only;
- a sheet whose rows nest two fields (`/`) and whose columns cross two fields (`*`),
  with parentheses: `_detail_block` keeps the operators and parentheses as stored, with
  each field in short form, and `_overview_line` keeps them with readable labels;
- a field and a filter whose caption holds a comma (`Sales, net`): `_overview_line`
  shows it in double quotes, so the list still splits correctly;
- `_detail_block` for a sheet that blends two datasources (`tests/two_datasources.py`):
  the header names both captions, its own first, and a field of the other datasource keeps
  its long form.

The existing tests of `tableau_analyze_visuals` pass unchanged.

Slow or integration tests: none.
