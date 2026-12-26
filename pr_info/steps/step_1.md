# Step 1 — Datasource filter rejects criteria of different kinds

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_1.md`)
> of issue #113. Write the tests first, then the code; one commit for the step.
> Change only what this step names.

## WHERE

- `src/tableau_local_mcp/tools/filters_datasource.py`
- `tests/tools/test_filters_datasource.py`

## WHAT

```python
def _check_unused_inputs(params: AddDatasourceFilterInput) -> str | None:
    """Reject criteria of more than one kind: include, exclude, or a range.

    An empty list or text counts as not given.

    Returns:
        An ``Error …`` reply naming every given criterion, or None.
    """
```

## HOW

In `tableau_add_datasource_filter`, right after `tree = _parse_workbook_for_edit(...)`:

```python
error = _check_unused_inputs(params)
if error:
    return error
```

Everything else stays the same: the "Provide include_values …" check, the field lookup and
the build. Add one sentence to the tool docstring: criteria of different kinds
(include, exclude, range) are an error.

## ALGORITHM

```
given = {"include_values": params.include_values, "exclude_values": params.exclude_values,
         "min_value": params.min_value, "max_value": params.max_value}
names = [name for name, value in given.items() if value]
kinds = count of truthy (include_values, exclude_values, min_value or max_value)
if kinds > 1: return f"Error: {', '.join(names[:-1])} and {names[-1]} can't be combined; give only one kind."
return None
```

## DATA

Returns `str | None`. Error example:
`Error: include_values, exclude_values, min_value and max_value can't be combined; give only one kind.`

## TESTS

`tests/tools/test_filters_datasource.py`, on the inline `_TWB`:

- Parametrized error test. Each case asserts the exact reply and that the cached workbook
  equals the one parsed before the call (`etree.tostring` before and after, as in `tests/tools/test_sets.py`):
  | inputs | reply names |
  |---|---|
  | include, exclude, min, max | `include_values, exclude_values, min_value and max_value` |
  | exclude, min | `exclude_values and min_value` |
  | exclude, max | `exclude_values and max_value` |
  | include, exclude | `include_values and exclude_values` |
  | include, min | `include_values and min_value` |
  | include, max | `include_values and max_value` |
- Empty input counts as not given: `include_values=["East"]`, `exclude_values=[]`,
  `min_value=""` → success, and the filter is an inclusive categorical filter.

Slow or integration tests that exercise this step: `tests/schema_cases/test_schema_cases.py`
(datasource filter cases) and `tests/test_failed_calls.py`. They must keep passing.
