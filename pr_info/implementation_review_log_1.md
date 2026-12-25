# review-implementation review log 1

## Round 1 — 2026-12-25

**Findings**:

`src/tableau_local_mcp/xml_helpers.py:351` — low — `_ref_matches_field` never matches a fully qualified input such as `[federated.a].[yr:Order Date:ok]`: `strip("[] ")` leaves `federated.a].[yr:Order Date:ok`, which can't equal the last bracket part. So `tableau_remove_worksheet_filter`, `tableau_remove_sort` and `tableau_remove_datasource_filter` reply "No matching …" for a reference copied from `tableau_list_filters` or the workbook XML. Take the last `].[` part of `wanted` before comparing.
`src/tableau_local_mcp/xml_helpers.py:356` — low — A plain field name doesn't match references with more than one prefix, such as the quick table calculation `[ds].[pcto:sum:Sales:qk]`: `":".join(parts[1:-1])` gives `sum:sales`. Removing filters or sorts for `Sales` leaves those in place; there's no test for this case.

**Decisions**:

tasks

- In src/tableau_local_mcp/xml_helpers.py `_ref_matches_field` (around line 351): when `wanted` is a fully qualified reference such as `[federated.a].[yr:Order Date:ok]`, take the last `].[`-separated part of `wanted`, then strip brackets and spaces before comparing. That way references copied from `tableau_list_filters` or the workbook XML match in `tableau_remove_worksheet_filter`, `tableau_remove_sort` and `tableau_remove_datasource_filter`. Add a test that removes a filter or sort by its fully qualified reference.
- In src/tableau_local_mcp/xml_helpers.py `_ref_matches_field` (around line 356): match a plain field name against references that have more than one derivation or aggregation prefix, such as the quick table calculation `[ds].[pcto:sum:Sales:qk]`. Compare the field-name part (the segment before the trailing type suffix) instead of `":".join(parts[1:-1])`. Add a test showing that removing filters or sorts for `Sales` also removes ones on `[ds].[pcto:sum:Sales:qk]`.

**Changes**:

rebase-needed

**Escalate reason**: rebase
