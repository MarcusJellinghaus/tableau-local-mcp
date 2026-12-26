# Step 10: The new `tableau_analyze_visuals` reply

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_10.md`). Implement
> step 10 only:
> 1. Write the tool tests, including the identifier round trips.
> 2. Rewrite `_format_visual_analysis` in `tools/analysis_visuals.py` with the formatters
>    from step 9:
>    - without a name: one line per worksheet, one per dashboard (unchanged form) and
>      `N actions: see tableau_list_actions`;
>    - with `worksheet_name`: the details;
>    - with `dashboard_name`: unchanged.
> 3. Drop the collector keys only the old formatter used (the string `reference_lines`,
>    the filter members).
> 4. Update the old Markdown tests, the docstring and `README.md`, and add a row to
>    `tests/tools/test_reply_sizes.py`.
>
> Finish with all checks passing and one commit.

## WHERE

- Modified: `src/tableau_local_mcp/tools/analysis_visuals.py` (`_analyze_actions`, `_shown`
  and the action Markdown go; the actions are counted only)
- Modified: `src/tableau_local_mcp/worksheet_view.py` (the old keys go: filters keep their
  `column` and `class` only; `reference_lines` strings give way to `ref_lines`)
- New: `tests/tools/test_analysis_visuals_compact.py`
- Modified: `tests/tools/test_analysis_visuals.py` and other tests asserting today's
  Markdown (`# Visual Analysis`, `### 📊`, `**Rows:**`, …); `tests/tools/test_reply_sizes.py`;
  `README.md`

## WHAT

`_format_visual_analysis` only, calling `_overview_line` and `_detail_block` from
`worksheet_view`. No new functions.

## HOW

- Without a name it calls `_fit` with `hint="worksheet_name or dashboard_name"`; with
  `worksheet_name` it calls `_fit(blocks, sep="\n\n", hint="worksheet_name")`.
- The action count uses `_workbook_actions(root)`; the `_describe_action` import goes if
  nothing else uses it.

## ALGORITHM

Overview without a name:
```
ws_lines = [_overview_line(...) for each direct worksheet]
db_lines = [_format_dashboard_overview(_read_dashboard(root, db)) for each direct dashboard]
entries = ws_lines + ("\n" + first db line, rest) + ["\n" + f"{n} actions: see tableau_list_actions"] (parts left out when empty)
return _fit(entries, hint="worksheet_name or dashboard_name")
```

With `worksheet_name`:
```
blocks = [_detail_block(root, info, info.get("measure_values", [])) for the matched sheets]
return _fit(blocks, sep="\n\n", hint="worksheet_name")
```

With both `worksheet_name` and `dashboard_name`, as today, the reply keeps both parts:
```
blocks = worksheet detail blocks + [_format_zone_block(_read_dashboard(root, db)) for the matched dashboards]
return _fit(blocks, sep="\n\n", hint="worksheet_name or dashboard_name")
```

## DATA

As in step 9: the overview line, the dashboard lines from #99, then
`3 actions: see tableau_list_actions`.

## TESTS

`tests/tools/test_analysis_visuals_compact.py`:
- the overview names every worksheet and dashboard and ends with the action count;
- a story's nested copies are not listed;
- `worksheet_name` gives the details: shelves in short form and reference line ids;
- a sheet that blends two datasources: the details name both datasources;
- the identifiers are accepted:
  - the `rows:` value of a sheet with one field on Rows works as input to
    `tableau_reorder_shelves`;
  - a long `[ds].[pcto:sum:Amount:qk]` and a field of another datasource also work there;
  - the reference line id removes the line in `tableau_remove_reference_line`;
- `dashboard_name` reply unchanged;
- `worksheet_name` and `dashboard_name` together: the reply holds the worksheet's
  details and the dashboard's zone block, and nothing about other sheets or dashboards;
- above the stopping point (many worksheets): ends after a complete line with
  `filter by worksheet_name or dashboard_name`.

Add the `tableau_analyze_visuals` row (built workbook with colour encodings) to
`tests/tools/test_reply_sizes.py`.

Slow or integration tests: none.
