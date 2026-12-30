# Step 18 (E4): `file_path` and `data_source_name` — worksheet and filter tools

**LLM prompt:** Read `pr_info/steps/summary.md`, issue #245 "Parameters — in many tools",
`pr_info/steps/step_17.md` (the rules of the three-step rename) and this file. Implement
step 18 only: change the tests, then the code, then make every check pass. One commit.
Mechanical: no behaviour change.

## WHERE

- Tool modules of this group: `worksheet_shelves.py`, `worksheets_manage.py`,
  `worksheets_create.py`, `worksheets_combo.py`, `encodings.py`, `color_palette.py`,
  `tooltips.py`, `formatting.py`, `themes.py`, `annotations.py`, `sorts.py`,
  `filters.py`, `filters_worksheet.py`, `filters_datasource.py`
- In these modules: the model fields and every `params.filepath` /
  `params.datasource_name` read; helpers keep their Python parameter names
- Descriptions, errors and hints of these tools naming the two inputs
  (`checks/report.py` hints that point to these tools)
- `tests/`: every call of these tools and every construction of their models, in
  whichever test file it stands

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

- All tests pass with the new names in the tests of these tools
  (`tests/tools/test_modify_shelves.py`, `test_modify_worksheet.py`,
  `test_worksheets_*.py`, `test_encoding*.py`, `test_tooltip*.py`, `test_formatting*.py`,
  `test_themes.py`, `test_annotations.py`, `test_sorts.py`, `test_filters*.py`,
  `test_remove_all.py`, `test_left_out_inputs.py`, `tests/checks/`, …, and every other
  test that calls these tools).
- `tests/test_project_dir.py`: unchanged count of tools with a path input.
- Slow/integration: `tests/test_mcp_client.py`, `tests/test_server.py`.
