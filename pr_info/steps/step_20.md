# Step 20 (E6): names of things, inputs without `new_`

**LLM prompt:** Read `pr_info/steps/summary.md`, issue #245 "Parameters" ("Names of
things", "Without new_", `name` in a list tool, odd case 7) and this file. Implement
step 20 only: change the tests, then the code, then make every check pass. One commit.
Mechanical: no behaviour change.

## WHERE

Input models and their reads in `src/tableau_local_mcp/tools/`, texts naming them, tests.

## WHAT

| Today | Tool | New |
|---|---|---|
| `param_name` | parameter tools | `parameter_name` |
| `source_worksheet` | `duplicate_worksheet` | `worksheet_name` |
| `new_caption` | `modify_data_source` | `new_name` |
| `field` | `describe_extract_table` | `field_name` |
| `refline_id` | `remove_reference_line` | `reference_line_id` |
| `text_match` | `remove_annotation` | `text` |
| `dbname`, `filename` | `modify_connection` | `database_name`, `file_name` |
| `new_formula`, `new_datatype` | `modify_calculated_field` | `formula`, `data_type` |
| `new_value`, `new_min`, `new_max`, `new_step`, `new_allowed_values` | `modify_parameter` | `current_value`, `min_value`, `max_value`, `step_size`, `values` |
| `allowed_values` | `add_parameter` | `values` |
| `new_members`, `new_top_n`, `new_top_direction`, `new_top_by_field` | `modify_set` | `members`, `top_n`, `top_direction`, `top_by_field` |
| `name` | `list_sets` | `set_name` |
| `name` | `list_parameters` | `parameter_name` |
| `name` | other list tools on `DatasourceSelector` | the name of the thing they list |
| `name` | `describe_workbook` | `sheet_name` |

`DatasourceSelector` goes: each list tool gets its own model on `DatasourceInput` with
its name field. `add_set` already uses the names on the right, and `add_parameter` does once its
`allowed_values` is `values` (row above); check that `modify_*` now match them exactly. The `datatype` inputs of other tools become
`data_type` here too.

## ALGORITHM

```
per row: rename model field, its reads, its texts, its test calls
search the old names in src/, tests/, docs/ → none left as an input name
```

## DATA

Schemas only; the snapshots regenerate.

## TESTS

- Change the calls in the tests of these tools (`tests/tools/test_parameters*.py`,
  `test_set_modify*.py`, `test_sets*.py`, `test_hyper*.py`, `test_workbook*.py`,
  `test_annotations.py`, `test_describe_workbook*.py`, `test_calc_field_modify*.py`, …).
- Add one case per renamed input that the old name is refused.
- Slow/integration: `tests/test_mcp_client.py`.
