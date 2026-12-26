# Step 5: `tableau_remove_parameter` refuses a parameter in use

## LLM prompt

Read `pr_info/steps/summary.md` and this file, then implement step 5 only. TDD: write the
tests first, then the tool change. One commit for the step.

## WHERE

- `src/tableau_local_mcp/tools/parameters.py`: `tableau_remove_parameter`
- New: `tests/tools/test_parameter_remove.py`
- `tests/schema_cases/cases_removal.py`: one more case
- `tests/test_mcp_client.py` `TOOL_LIST_LIMIT` and `tests/tool_snapshot.json`: only if their
  tests fail

## WHAT

`_parameter_column` stays. `params_ds.remove(col)` becomes
`note = _remove_unused(root, params_ds, col)`.

## HOW

- `from tableau_local_mcp.field_removal import _remove_unused`
- Docstring: one added sentence, e.g. `A parameter still in use is not removed; the error
  says where it is used.`
- The Parameters datasource stays when its last parameter goes.

## ALGORITHM

```
params_ds, col = _parameter_column(root, params.param_name)
note = _remove_unused(root, params_ds, col)
_store_workbook(params.filepath, tree)
return reply + note
```

## DATA

Reply unchanged apart from the optional note line.

## TESTS

- `tests/tools/test_parameter_remove.py`:
  - "Rate" used by the formula of "Net": refused; the error names formula 'Net' and the
    "add a new one under another name" hint
  - a parameter control left in a phone layout: refused, `no tool can change it`
  - an unused parameter with copies in two sheets: removed with its copies and cards
  - a parameter with only a leftover copy: removed, copy gone
  - a parameter used only in values stored per story point (`_STORY` of
    `tests/tools/test_parameters.py`): removed; the values in `<currentDeltas>` stay
  - the last parameter removed: `<datasource name='Parameters'>` stays
- `tests/schema_cases/cases_removal.py`: remove Threshold on `parameter_copies(BASE_TWB)`;
  no copy left, the schema accepts it
- The existing `remove_parameter-only_one` case still passes
- Slow or integration tests: none
