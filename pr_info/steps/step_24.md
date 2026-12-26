# Step 24: missing dependencies in shelves, filters and sorts

## LLM prompt

Read `pr_info/steps/summary.md`, then this file. Implement step 24 only: cases and tests first,
then the code, until they and all project checks pass. Make exactly one commit.

## WHERE

- `src/tableau_local_mcp/tools/worksheets_modify.py` (`tableau_modify_worksheet` shelves,
  `tableau_reorder_shelves`)
- `src/tableau_local_mcp/tools/filters_worksheet.py` (`tableau_add_worksheet_filter`,
  `tableau_add_relative_date_filter`)
- `src/tableau_local_mcp/tools/sorts.py` (`tableau_add_sort`)
- Tests: `tests/schema_cases/cases_worksheets.py`, `tests/schema_cases/cases_filters.py`
  (new), `tests/tools/test_worksheets_modify.py`, `tests/tools/test_filters_worksheet.py`,
  `tests/tools/test_sorts.py`

## WHAT

Every field these tools put into a view also gets its dependencies through the one helper
`_add_dependencies(view, ds, infos)` (step 1).

- `tableau_modify_worksheet` `add_rows` / `add_cols`:
  - datasource: `_find_ws_datasource(root, ws, params.datasource_name)` (replaces the local
    lookup and `field_map` / `_resolve_field_ref`),
  - fields: `_resolve_field_full` (unknown → `Error` as today),
  - shelf text: `_build_shelf([current, *new_refs])` when the shelf has text, else
    `_build_shelf(new_refs)`; a nested `(a / b)` becomes `((a / b) / c)`,
  - `clear_rows` / `clear_cols` set the text to `None`.
- `tableau_reorder_shelves`: `_shelf_ref` also returns the info it resolved; the infos are
  passed to `_add_dependencies` per datasource.
- Filters and sorts: build the info with
  `_resolve_field_full(f"{prefix}:{internal}:{suffix}", ds, ds_name)` for the column they
  write (and for a computed sort's `using` field), then `_add_dependencies`.
- A `<view>` that is missing is created with `_insert_in_order(table, "view", _TABLE_ORDER)`.

## HOW

- `_shelf_ref(...) -> tuple[str, dict[str, Any], etree._Element] | None`: (ref to write, info,
  datasource element). For a qualified ref with a table-calc prefix, the info is the base
  field (`prefix:name:suffix`, the last three parts).
- Dependencies are added after all checks passed, right before the store.

## ALGORITHM (`tableau_modify_worksheet` add)

```
ds, ds_name = _find_ws_datasource(root, ws, params.datasource_name)
infos = [_resolve_field_full(f, ds, ds_name) or return error for f in add_rows]
el = table.find("rows") or _insert_in_order(table, "rows", _TABLE_ORDER)
refs = [i["qualified_ref"] for i in infos]
el.text = _build_shelf([el.text.strip(), *refs] if el.text and el.text.strip() else refs)
_add_dependencies(view, ds, infos)
```

## DATA

Replies as today.

## Size

`worksheets_modify.py` (535 lines) and `filters_worksheet.py` (534) are at risk (summary,
"600-line limit"); removing the `field_map` lookup shrinks the first. If either would pass
600: `tableau_reorder_shelves` and `tableau_swap_rows_cols` move to a new
`tools/worksheets_shelves.py`, and `tableau_add_relative_date_filter` moves to a new
`tools/filters_relative_date.py` (each registered in `server.py`); the step says so.

## TESTS

- Cases: modify with `add_rows=['Order Date']` on Sheet 1 (xpath: shelf text
  `([federated.sales].[none:Region:nk] / [federated.sales].[none:Order Date:ok])` and the
  column-instance); `add_cols` on a nested shelf (setup: `tableau_modify_worksheet` with
  `add_cols=['Region']` on Sheet 1, giving cols `(Amount / Region)`; the case then adds
  `Order Date`, xpath on `((… / …) / …)` — `tableau_reorder_shelves` can't add fields); reorder
  shelves with a new field; worksheet filter, relative date filter, natural / computed sort
  on a field not yet in the view (xpath on its `column-instance`).
- `test_worksheets_modify.py`: nested shelf `(a / b)` plus `c` gives `((a / b) / c)`.
- `test_filters_worksheet.py`, `test_sorts.py`: the dependency is added once, also when called
  twice.
- `tests/test_failed_calls.py` cases `modify_worksheet`, `filter_*`, `sort` still pass.
- Slow / integration tests: none.
