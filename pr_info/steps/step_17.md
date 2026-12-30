# Step 17 (E3): `file_path` and `data_source_name`

**LLM prompt:** Read `pr_info/steps/summary.md`, issue #245 "Parameters — in many tools"
and this file. Implement step 17 only: change the tests, then the code, then make every
check pass. One commit. Mechanical: no behaviour change.

## WHERE

- Every input model in `src/tableau_local_mcp/tools/` and `models_common.py`:
  `filepath` → `file_path`, `datasource_name` → `data_source_name`, and every
  `params.filepath` / `params.datasource_name` read
- Helpers whose parameter is the input name (`_datasource_note(root, datasource_name, ds)`
  and the like) keep their Python parameter names; only the model fields change
- Texts naming the inputs: errors, hints, descriptions, `INSTRUCTIONS`, `docs/`,
  `README.md`, `tests/LLM_TEST_PLAN.md`, `tests/llm_test_*.py`
- `tests/`: every call (`filepath=` in 148 files, `datasource_name=` in 40),
  `tests/test_project_dir.py` (`"file_path"` in the schema count and
  `model_construct(file_path=…)`), `tests/test_tool_snapshot.py`
  (`test_schema_change_breaks_snapshot` edits `file_path`)

## WHAT

No new functions.

## ALGORITHM

```
replace the field names in models and their reads; then in tests
search "filepath" and "datasource_name" across src/, tests/, docs/ → only Python
  parameter names of helpers and XML wording remain
```

## DATA

Schemas: the two input names; tool snapshot and description snapshot regenerate.

## TESTS

- All tests pass with the new names; `tests/test_project_dir.py` finds the same number
  of tools with `file_path` as the schemas list.
- Slow/integration: `tests/test_mcp_client.py`, `tests/test_server.py`.
