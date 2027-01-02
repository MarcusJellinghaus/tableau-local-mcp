# Step 3: dataclass, function, arguments, local variables, docstrings

## LLM prompt

> Read `pr_info/steps/summary.md` and `pr_info/steps/step_3.md`, and implement step 3.
> Renaming only: no change in behaviour. Follow the word rules in the summary.

## WHERE / WHAT

All paths under `src/tableau_local_mcp/`.

### With `rename_symbol`

| File | Old | New |
|---|---|---|
| `data_source_info.py` | `DatasourceInfo` | `DataSourceInfo` |
| `tools/parameters.py` | `_format_param_value` | `_format_parameter_value` |

### With the script (one map per file)

A file can appear in several rows (`tools/mark_properties.py`): merge them into its one map.

| File | Old → new |
|---|---|
| `workbook_io.py`, `hyper_engine.py`, `tools/workbook.py` | `filepath` → `file_path` |
| `xml_helpers.py` | `datasource_name` → `data_source_name`, `param_name` → `parameter_name`, `params_ds` → `parameters_ds` |
| `tools/worksheets_create.py` | `datasource_name` → `data_source_name`, `cols` → `columns`, `cols_el` → `columns_el`, `ds_param` → `data_source_parameter` |
| `tools/worksheet_shelves.py` | `datasource_name` → `data_source_name`, `cols_el` → `columns_el`, `ds_param` → `data_source_parameter` |
| `tools/field_dependencies.py`, `tools/field_properties.py` | `datasource_name` → `data_source_name` |
| `worksheet_view.py` | `cols_elem` → `columns_elem` |
| `dashboard_build.py` | `param_name` → `parameter_name` |
| `annotation_xml.py` | `cols` → `columns` (`_add_corners`: the Columns shelf position) |
| `tools/parameters.py` | `params_ds` → `parameters_ds`, `param_col` → `parameter_col`, `param` → `parameter` |
| `describe/data_sources.py` | `params_ds` → `parameters_ds`, `params` → `parameters`, `size_param` → `size_parameter` |
| `describe/markdown.py` | `param` → `parameter`, `params` → `parameters` |
| `formula_fields.py` | `param_hits` → `parameter_hits`, `params` → `parameters` |
| `field_uses.py` | `params` → `parameters` |
| `tools/mark_properties.py` | `enc_type` → `mark_property`, `legend_type` → `mark_property` |
| `legend_xml.py` | `legend_type` → `mark_property` |
| `field_refs.py`, `filter_sharing.py`, `action_fields.py`, `parameter_action.py`, `tools/annotations.py`, `tools/filters_worksheet.py`, `tools/mark_properties.py`, `tools/worksheets_combo.py` | `ds_param` → `data_source_parameter` |
| `tests/test_field_refs.py`, `tests/tools/test_groups_on_sheets.py` | `ds_param` → `data_source_parameter` |

### Locals named `params` in tool modules, with `edit_file`

`params` → `parameters` where the local holds parameters or the Parameters data source. Not
with the script: in these files `params` is also the tool's input argument, which stays.

- `tools/field_organization.py`: the local assigned from `_parameters_ds(root)`.
- `tools/field_properties.py`: both locals assigned from `_parameters_ds(...)`.
- `tools/describe_workbook.py`, `_count_line`: the parameter count, also inside the f-string.

### Strings, with `edit_file`

- Dict key `"cols_shelf"` → `"columns_shelf"`: `worksheet_view.py`,
  `tools/describe_workbook.py`, `describe/markdown_sheets.py`.
- `tests/test_field_refs.py`: the `parametrize` name `"ds_param"`.

### Docstrings and comments

- Renamed names in docstrings and comments, e.g. ``ds_param`` in `field_refs.py`.
- `tools/workbook_format.py` module docstring: "MCP tool that formats a whole workbook."
- `tools/workbook_format.py`, `Raises:`: "no theme property" → "no format setting". Leave the
  message `"No theme properties were provided."` as it is.
- `tools/formatting.py`: "a theme writes" → "modify_workbook_format writes".
- `tools/mark_properties.py` docstrings ("encoding" for an XML element stays):
  - module: "add and remove worksheet encodings" → "add and remove mark properties".
  - `AddMarkPropertyInput`: "on an encoding shelf of a worksheet" → "on a mark property of a
    worksheet".
  - `RemoveMarkPropertyInput`: "clearing an encoding shelf of a worksheet" → "clearing a mark
    property of a worksheet".

## HOW

1. `rename_symbol`, then the script probe from the summary:
   `FILES: dict[str, dict[str, str]]` from the table, `rename()` per file.
2. Fix the names inside f-strings the checks report (mostly `workbook_io.py`,
   `mark_properties.py`, `xml_helpers.py`, `legend_xml.py`).
3. Look for a clash: a new name that already existed in the same function. If there is one,
   the two must stay two variables; write one line to `pr_info/.blocked.txt` and stop.
4. Update `docs/architecture/architecture.md` for renamed private names.
5. Delete the probe.

## ALGORITHM

```
for path, names in FILES.items():
    write(path, rename(read(path), names))
```

## DATA

`FILES`: path relative to the repo root → `{old: new}`.

## TESTS

No new tests. The existing suite passes; all three snapshot files are unchanged.
Slow/integration tests for this step: none.
