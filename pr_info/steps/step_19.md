# Step 19 (E5): `file_path` and `data_source_name` — dashboard and action tools; no old name left

**LLM prompt:** Read `pr_info/steps/summary.md`, issue #245 "Parameters — in many tools",
`pr_info/steps/step_17.md` (the rules of the three-step rename) and this file. Implement
step 19 only: change the tests, then the code, then make every check pass. One commit.
Mechanical: no behaviour change.

## WHERE

- Tool modules of this group: `dashboards.py`, `dashboard_items.py`,
  `dashboard_tree.py`, `actions.py`, and every tool module that steps 17 and 18 did not
  change and still has `filepath` or `datasource_name`
- In these modules: the model fields and every `params.filepath` /
  `params.datasource_name` read; helpers keep their Python parameter names
- Descriptions, errors and hints of these tools naming the two inputs
- Texts naming the inputs across the project: `INSTRUCTIONS` in `app.py`, `docs/`,
  `README.md`, `tests/LLM_TEST_PLAN.md`, `tests/llm_test_*.py`
- `tests/`: every call of these tools and every construction of their models
- `tests/test_project_dir.py`: recognises only `file_path` again
  (`model_construct(file_path=…)`); `tests/test_tool_snapshot.py`
  (`test_schema_change_breaks_snapshot` edits `file_path`)

## WHAT

No new functions.

## ALGORITHM

```
replace the field names in the models of this group and their reads; then the test calls
search "filepath" and "datasource_name" across src/, tests/, docs/, README → only Python
  parameter names of helpers and XML wording remain
```

## DATA

Schemas of this group: the two input names; tool and description snapshots regenerate.

## TESTS

- All tests pass with the new names in the tests of these tools
  (`tests/tools/test_dashboard*.py`, `test_modify_dashboard.py`, `test_action*.py`, …,
  and every other test that calls these tools).
- `tests/test_project_dir.py` finds the same number of tools with `file_path` as the
  schemas list, and no tool with `filepath`; `tests/test_tool_snapshot.py`.
- Slow/integration: `tests/test_mcp_client.py`, `tests/test_server.py`.
