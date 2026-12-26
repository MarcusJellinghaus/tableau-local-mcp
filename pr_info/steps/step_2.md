# Step 2: schema cases for the updated copies

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_2.md` exactly. Step 1 is
> done: `parameter_copies` exists in `tests/schema_cases/schema_case.py` and
> `tableau_modify_parameter` updates the copies. Add only the schema cases; keep `BASE_TWB`
> unchanged. One commit for this step.

## WHERE

- `tests/schema_cases/cases_datasource.py`: two new entries in `_PARAMETER_CASES`

## WHAT

Two `Case` entries, both with `prepare=parameter_copies` (imported from
`schema_cases.schema_case`):

```python
Case(
    "modify_parameter-copies_value",
    parameters.tableau_modify_parameter,
    parameters.ModifyParameterInput,
    {"param_name": "Threshold", "new_value": "42"},
    xpath=...,  # see DATA
    prepare=parameter_copies,
),
Case(
    "modify_parameter-copies_range_to_list",
    parameters.tableau_modify_parameter,
    parameters.ModifyParameterInput,
    {"param_name": "Threshold", "new_allowed_values": ["10", "20"]},
    xpath=...,  # see DATA
    prepare=parameter_copies,
),
```

## HOW

`test_modifying_tool_writes_valid_xml` in `tests/schema_cases/test_schema_cases.py` already
runs every case: it applies `prepare` to `BASE_TWB`, calls the tool, validates the result
against the schema and checks the xpath. No change to the test runner.

If the schema rejects the workbook because of XML that `parameter_copies` inserted (not
because of what the tool wrote), fix that XML in `parameter_copies`. Step 1's tests must still
pass afterwards.

## ALGORITHM

None; data only.

## DATA

Both xpaths select the `/workbook` element only when every copy is up to date. Let
`C = //datasource-dependencies[@datasource='Parameters']/column[@name='[Parameter 1]']`:
- `copies_value`: `/workbook[count(C)=4][not(C[@value and @value!='42'])][not(C/calculation[@formula!='42'])]`
- `copies_range_to_list`: `/workbook[count(C)=4][not(C/range)][count(C[@param-domain-type='list']/members[member[@value='20']])=4]`

The xpath doesn't reach story-point deltas: `parameter_copies` adds none.

## TESTS

- `tests/schema_cases/test_schema_cases.py` runs the two new cases; the file itself stays
  unchanged.
- Slow or integration tests exercising this step: none.
