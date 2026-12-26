# Step 3 — Set rejects members together with Top N inputs

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_3.md`)
> of issue #113. Write the tests first, then the code; one commit for the step.
> Change only what this step names.

## WHERE

- `src/tableau_local_mcp/tools/sets.py`
- `tests/tools/test_sets.py`

## WHAT

```python
def _check_unused_inputs(params: AddSetInput) -> str | None:
    """Reject members together with any Top N input.

    top_direction counts as given only as "bottom": "top" is the default.
    An empty list or text counts as not given.

    Returns:
        An ``Error …`` reply naming every given input, or None.
    """
```

## HOW

In `tableau_add_set`, right after `tree = _parse_workbook_for_edit(...)`, before
`_find_datasource`, the duplicate-name check, the `top_direction` check and the
`top_by_field` lookup:

```python
error = _check_unused_inputs(params)
if error:
    return error
```

Relax the existing `top_direction` check so that `""` passes when `members` is given:

```python
if params.top_direction not in ("top", "bottom") and not (
    params.members and not params.top_direction
):
    return "Error: top_direction must be 'top' or 'bottom', not '…'."
```

Add one sentence to the tool docstring: members together with Top N inputs are an error.

## ALGORITHM

```
top_n_inputs = {"top_n": params.top_n, "top_by_field": params.top_by_field,
                "top_direction": params.top_direction == "bottom"}
names = [n for n, v in top_n_inputs.items() if v]
if params.members and names:
    names = ["members", *names]
    return f"Error: {', '.join(names[:-1])} and {names[-1]} can't be combined; give only one kind."
return None
```

## DATA

Returns `str | None`. Error example:
`Error: members, top_n and top_by_field can't be combined; give only one kind.`

## TESTS

`tests/tools/test_sets.py`, on `BASE_TWB`, `set_name="S"`, `field_name="Region"`:

- Add cases to the existing `test_bad_argument_is_an_error_and_changes_nothing`, which
  already checks that the workbook is unchanged:
  | given with `members=["East"]` | reply starts with |
  |---|---|
  | `top_n=5`, `top_by_field="Amount"` | `Error: members, top_n and top_by_field can't be combined; give only one kind.` |
  | `top_n=5` | `Error: members and top_n can't be combined` |
  | `top_by_field="Amount"` | `Error: members and top_by_field can't be combined` |
  | `top_direction="bottom"` | `Error: members and top_direction can't be combined` |
  | `top_n=5`, `top_by_field="Nope"` | `Error: members, top_n and top_by_field can't be combined` (not "not found") |
  | `top_direction="up"` | `Error: top_direction must be 'top' or 'bottom'` |
  | no members: `top_n=5`, `top_by_field="Amount"`, `top_direction=""` | `Error: top_direction must be 'top' or 'bottom'` |
- Parametrized success test, asserting a manual set with member `"East"` is written:
  `members` + `top_direction="top"`; `members` + `top_direction=""`;
  `members` + `top_by_field=""` (empty text counts as not given).

Slow or integration tests that exercise this step: `tests/schema_cases/test_schema_cases.py`
(set cases in `cases_datasource.py`) and `tests/test_failed_calls.py` (`set_empty`).
They must keep passing.
