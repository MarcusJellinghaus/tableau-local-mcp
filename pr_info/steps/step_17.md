# Step 17 (E3): `file_path` and `data_source_name` — read, workbook, field, set and parameter tools

**LLM prompt:** Read `pr_info/steps/summary.md`, issue #245 "Parameters — in many tools"
and this file. Implement step 17 only: change the tests, then the code, then make every
check pass. One commit. Mechanical: no behaviour change.

The rename of `filepath` → `file_path` and `datasource_name` → `data_source_name` runs in
three steps, one group of tool modules each (17, 18, 19). Each step changes the input
models of its group together with every test call of those tools, wherever it stands, and
the texts naming those inputs in those tools, so every step stays green. Between the
steps some tools take `file_path` and others still `filepath`.

## WHERE

- Shared models in `src/tableau_local_mcp/models_common.py` (`ReadWorkbookInput`,
  `DatasourceInput`, `DatasourceSelector`) and every tool that uses them
- Tool modules of this group: `workbook.py`, `workbook_check.py`, `workbook_create.py`,
  `describe_workbook.py`, `custom_sql.py`, `hyper.py`, `field_dependencies.py`,
  `calc_fields.py`, `field_organization.py`, `field_properties.py`, `groups_bins.py`,
  `sets.py`, `parameters.py`, and the tool modules of `modify_connection` and
  `modify_data_source`
- In these modules: the model fields and every `params.filepath` /
  `params.datasource_name` read; helpers whose parameter is the input name
  (`_datasource_note(root, datasource_name, ds)` and the like) keep their Python
  parameter names
- Descriptions, errors and hints of these tools naming the two inputs
- `tests/`: every call of these tools and every construction of their models
  (`filepath=`, `datasource_name=`), in whichever test file it stands
- `tests/test_project_dir.py`: `_filepath_tools` and the schema count recognise a tool
  whose model has `filepath` or `file_path`; `model_construct` uses the path field that
  model has (step 19 drops `filepath`)

## WHAT

No new functions.

## ALGORITHM

```
replace the field names in the models of this group and their reads; then the test calls
search "filepath" and "datasource_name" in these modules and in the test calls of their
  tools → only Python parameter names of helpers and XML wording remain
```

## DATA

Schemas of this group: the two input names; tool and description snapshots regenerate.

## TESTS

- All tests pass with the new names in the tests of these tools (`tests/tools/test_workbook*.py`,
  `test_describe_workbook*.py`, `test_hyper*.py`, `test_calc_field*.py`,
  `test_field_*.py`, `test_sets*.py`, `test_parameters*.py`, …, and every other test
  that calls these tools).
- `tests/test_project_dir.py` finds the same number of tools with a path input as the
  schemas list, with both names in use.
- Slow/integration: `tests/test_mcp_client.py`, `tests/test_server.py`.
