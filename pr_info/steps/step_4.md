# Step 4 — Single-datasource writing tools

## LLM prompt

> Read `pr_info/steps/summary.md`, issue #106 and this file. Implement step 4 only: tests
> first, then switch create worksheet, combo chart, worksheet filter, reference line,
> encoding and modify worksheet to `_resolve_sheet_field`. Success replies don't change.
> `tools/filters_worksheet.py` must not grow beyond 600 lines; if it would, write one
> line to `pr_info/.blocked.txt` and stop. One commit.

## WHERE

| File | Call that changes | `ds_param` |
|---|---|---|
| `tools/worksheets_create.py` | `_resolve_field_full(fname, ds_elem, ds_name)` | True |
| `tools/worksheets_combo.py` | the dimension and both measure calls | True |
| `tools/filters_worksheet.py` | `tableau_add_worksheet_filter` | True |
| `tools/annotations.py` | `tableau_add_reference_line` | True |
| `tools/encodings.py` | `tableau_add_encoding` | True |
| `tools/worksheets_modify.py` | `tableau_modify_worksheet` | True |

## WHAT / HOW

- Replace `_resolve_field_full(x, ds, ds_name)` with
  `_resolve_sheet_field(root, x, ds, ds_param=True)` (import from
  `tableau_local_mcp.field_refs`). The None branch and its message stay as they are.
- `tableau_add_encoding` with `aggregation` on a measure: replace the second lookup by
  `_field_info(info["column_elem"], ds_name, (_AGG_PREFIX[agg],), "qk")` and drop its
  None check. No text is rebuilt from `internal_name`.
- Drop imports that become unused.
- `tools/filters_worksheet.py` (600 lines): the new `field_refs` import adds a line, and
  the `_resolve_field_full` import stays until step 7 (the relative date filter still
  uses it). Drop the line `ds_name = ds_elem.get("name", "")` of
  `tableau_add_worksheet_filter`, which nothing uses after the change, so the file stays
  at 600 lines.

## ALGORITHM

none (call replacement)

## DATA

Unchanged: the info dict feeds `_add_dependencies` and the shelves as before.

## TESTS

`tests/tools/test_field_refs_writing.py` uses `tests/two_datasources.py`. It is
parametrized over the six tools, with one argument set per tool that places the field
(create: rows, colour, `measure_filter`; combo: `measure_1`; filter; reference line;
encoding; modify: `add_rows`). For each tool it checks:
- `[federated.a].[sum:Amount:qk]` and `[Sales].[sum:Amount:qk]` write exactly
  `[federated.a].[sum:Amount:qk]`, and the `column-instance` name is
  `[sum:Amount:qk]`;
- `[federated.a].[Amount]` gives the same as `Amount`, and `[federated.a].[Cost]` gives
  the same as `Cost`: the field with the caption `Cost` (`[Calculation_9]`), not the field
  whose internal name is `[Cost]` (caption `Unit Cost`), so caption comes before internal
  name for the bracketed part too;
- `[federated.b].[sum:Amount:qk]` → `belongs to 'Plan', not 'Sales'. Set datasource_name.`,
  and the cached workbook is unchanged;
- `[nope].[sum:Amount:qk]` → `Unknown datasource [nope] in [nope].[sum:Amount:qk].`,
  unchanged;
- `foo:Amount:qk` → unknown prefix error, unchanged;
- `pcto:sum:Amount:qk` (a table-calc form) → error, unchanged;
- `[federated.a].[:Measure Names]` → the tool's not-found error, unchanged.

Separate tests:
- Encoding with `aggregation='avg'` and `[federated.a].[sum:Amount:qk]` writes
  `[federated.a].[avg:Amount:qk]`; `[federated.b]…` → error.
- `Size [cm]` through create worksheet writes `[federated.a].[sum:Size [cm]]:qk]`.
- `sum:Cost:qk` through create worksheet writes `[sum:Cost:qk]`, not
  `[sum:Calculation_9:qk]`.
- The sample's object-id column (`tests/sample_workbooks/basic/demo.twbx`, copied to
  `tmp_path` as `tests/tools/test_workbook.py` does), through create worksheet:
  - by its internal name `[__tableau_internal_object_id__].[demo.csv_…]` and as
    `[<ds>].[__tableau_internal_object_id__].[cnt:demo.csv_…:qk]`;
  - rows are exactly `[<ds>].[__tableau_internal_object_id__].[cnt:demo.csv_…:qk]`;
  - the `column-instance` name is `[__tableau_internal_object_id__].[cnt:demo.csv_…:qk]`.

Existing tests of these tools keep passing; the schema cases
(`tests/schema_cases/test_schema_cases.py`) keep passing.

Slow or integration tests: none.
