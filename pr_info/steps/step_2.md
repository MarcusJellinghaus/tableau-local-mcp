# Step 2 — Worksheet filter rejects inputs its kind doesn't use

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_2.md`)
> of issue #113. Write the tests first, then the code; one commit for the step.
> Change only what this step names.

## WHERE

- `src/tableau_local_mcp/tools/filters_worksheet.py`
- `tests/tools/test_filters_worksheet.py`

## WHAT

```python
# (filter_type, mode) -> the inputs that kind of filter uses
_USED_INPUTS: dict[tuple[str, str], set[str]] = {
    ("categorical", "include"): {"values"},
    ("categorical", "exclude"): {"values"},
    ("categorical", "all"): set(),
    ("quantitative", "range"): {"min_value", "max_value"},
    ("quantitative", "min"): {"min_value"},
    ("quantitative", "max"): {"max_value"},
}


def _check_unused_inputs(params: AddWorksheetFilterInput) -> str | None:
    """Reject an unknown filter_type or mode, then inputs that kind of filter doesn't use.

    filter_type and mode are compared in lower case; an empty list or text counts
    as not given.

    Returns:
        An ``Error …`` reply, or None when the inputs fit the filter.
    """
```

## HOW

In `tableau_add_worksheet_filter`, right after `tree = _parse_workbook_for_edit(...)`,
before the worksheet lookup:

```python
error = _check_unused_inputs(params)
if error:
    return error
```

The build branches stay as they are. Their "'values' required" and "'min_value' required"
checks now run after the unused-inputs check, which gives the order the issue asks for. Their
unknown-mode / unknown-type `else` branches can no longer be reached and stay. Add one
sentence to the tool docstring: inputs the chosen filter_type and mode don't use are an error.

## ALGORITHM

```
filter_type, mode = params.filter_type.lower(), params.mode.lower()
types = {t for t, _ in _USED_INPUTS}; if filter_type not in types: return "Error: Unknown filter_type '…'. Use 'categorical' or 'quantitative'."
if (filter_type, mode) not in _USED_INPUTS: return "Error: Unknown mode '…' for {filter_type} filter. Use: " + modes of that type
given = {"values": params.values, "min_value": params.min_value, "max_value": params.max_value}
unused = [n for n, v in given.items() if v and n not in _USED_INPUTS[(filter_type, mode)]]
if unused: return f"Error: {joined} {is/are} not used by {filter_type} filters with mode '{mode}'; omit {it/them}."
```

`joined` is `a`, `a and b` or `a, b and c`, written inline; there is no shared helper.

## DATA

Returns `str | None`. Error examples:
- `Error: min_value is not used by categorical filters with mode 'include'; omit it.`
- `Error: values, min_value and max_value are not used by categorical filters with mode 'all'; omit them.`

## TESTS

`tests/tools/test_filters_worksheet.py`, on `_twb(_filter("none:Region:ok"))`, worksheet
`Sheet 1`, field `Region` (categorical) or `Sales` (quantitative):

- Parametrized error test. Each case asserts the reply and that the cached workbook equals
  the one parsed before the call:
  | filter_type / mode | given | reply |
  |---|---|---|
  | categorical / include (defaults) | values, min, max | `min_value and max_value are not used by categorical filters with mode 'include'; omit them.` |
  | quantitative / range | values, min, max | `values is not used by quantitative filters with mode 'range'; omit it.` |
  | categorical / all | values | `values is not used by categorical filters with mode 'all'; omit it.` |
  | quantitative / min | min, max | `max_value is not used by quantitative filters with mode 'min'; omit it.` |
  | quantitative / max | min, max | `min_value is not used by quantitative filters with mode 'max'; omit it.` |
  | categorical / exclude | values, min, max | `min_value and max_value … mode 'exclude'; omit them.` |
  | categorical / all | min, max | `min_value and max_value … mode 'all'; omit them.` |
  | categorical / all | values, min, max | `values, min_value and max_value … mode 'all'; omit them.` |
  | defaults | min only | `min_value is not used by categorical filters with mode 'include'; omit it.` (not "'values' required") |
  | `Quantitative` / `MIN` | min, max | `max_value … quantitative filters with mode 'min'` (lower case) |
  | `bogus` / default | min | starts with `Error: Unknown filter_type` |
  | categorical / `bogus` | min | starts with `Error: Unknown mode` |
- Empty input counts as not given: `values=["East"]`, `min_value=""`, `max_value=""` → success;
  quantitative `min` on `Sales` with `values=[]`, `min_value="1"` → success.

Slow or integration tests that exercise this step: `tests/schema_cases/test_schema_cases.py`
(worksheet filter cases, `cases_filters.py`, `cases_dashboards.py`) and `tests/test_failed_calls.py`
(`filter_mode`, `filter_type`). They must keep passing.
