# Step 26: cases for the remaining tools, completeness check

## LLM prompt

Read `pr_info/steps/summary.md`, then this file. Implement step 26 only: add the remaining
cases, then the completeness test, until they and all project checks pass. Make exactly one
commit.

## WHERE

- `tests/schema_cases/cases_datasource.py`, `cases_filters.py`, `cases_dashboards.py` (new),
  `cases_worksheets.py`, `cases_annotations.py`
- `tests/schema_cases/test_schema_cases.py` (completeness test)
- Production code only if a new case finds invalid XML (see below)

## WHAT

One case per main option for every modifying tool that has none yet. Find them with the
`modifying_tools` fixture minus the tools in `CASES`. Expected (from #48, #64, #77 and tools
without a bug here):

- Datasource: `tableau_add_calculated_field`, `tableau_remove_calculated_field`,
  `tableau_add_alias`, `tableau_organize_folders`, `tableau_add_table_calculation`,
  `tableau_hide_field`, `tableau_set_field_description`, `tableau_set_default_aggregation`,
  `tableau_convert_field_role`, `tableau_set_geo_role`, `tableau_add_datasource_filter`,
  `tableau_remove_datasource_filter`, `tableau_remove_set`, `tableau_remove_parameter`,
  `tableau_set_datasource_caption`
- Worksheet: `tableau_remove_worksheet_filter`, `tableau_remove_sort`
- Dashboards and actions: `tableau_create_dashboard`, `tableau_modify_dashboard`,
  `tableau_rename_dashboard`, `tableau_remove_dashboard`, `tableau_add_dashboard_object`,
  `tableau_add_dashboard_filter`, `tableau_add_dashboard_container`,
  `tableau_set_dashboard_layout`, `tableau_set_dashboard_size`, `tableau_build_layout_tree`,
  `tableau_add_action`, `tableau_remove_action`

Completeness test:

```python
def test_every_modifying_tool_has_a_case(modifying_tools: dict[str, Any]) -> None:
    assert {case.tool.__name__ for case in CASES} == set(modifying_tools)
```

## HOW

- Remove tools get a `setup` that adds what they remove; dashboard filter and actions get the
  setups their tests in `tests/tools/` use (dashboard, worksheet filter).
- Case ids are unique: `"<tool without tableau_>-<option>"`.
- Every case file stays below 600 lines; split a file when needed.
- If a case finds invalid XML, fix the tool in this step only when the fix is a one-line
  placement or attribute change; otherwise write one line naming the tool and the schema
  error to `pr_info/.blocked.txt` and stop.

## ALGORITHM

```
missing = set(modifying_tools) - {c.tool.__name__ for c in CASES}
for each missing tool: add one case per main option to the matching cases file
assert set equality in test_every_modifying_tool_has_a_case
```

## DATA

`CASES` in `test_schema_cases.py` concatenates all case files' lists.

## TESTS

- The new cases and `test_every_modifying_tool_has_a_case`.
- `tests/test_failed_calls.py::test_modifying_tools_do_not_use_the_cached_tree` still passes.
- Slow / integration tests: none.
