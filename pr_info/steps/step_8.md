# Step 8: calculated field tools on something else (h, part of j)

## LLM prompt

> Implement step 8 of issue #268. Read `pr_info/steps/summary.md` and `pr_info/steps/step_8.md`.
> Write the tests first, then extend the messages in `tools/calc_fields.py`. Add no type detection.
> Finish with the project's checks passing.

## WHERE

`src/tableau_local_mcp/tools/calc_fields.py`

## WHAT

`remove_calculated_field`:

- Not found (the answer for a set or a parameter): after `_FIELD_NAMES_HINT` add
  `Remove a set with remove_set, a parameter with remove_parameter.`
- `'…' is not a calculated field and cannot be removed.`: add
  `To hide it, use modify_field.`

Groups and bins are removed by this tool as before.

`_find_calculated_field` (`modify_calculated_field`): both refusals, "isn't a calculated field"
and `Unknown field '…'` (after `_FIELD_NAMES_HINT`), get the same sentence:

```
Change a set with modify_set, a group with modify_group, a parameter with modify_parameter, a bin with modify_field.
```

Keep it in one module constant. Adding it to both covers all four object types.

## HOW / ALGORITHM / DATA

Text only; same `ToolFailure`.

## TESTS

- `tests/test_next_steps.py`:
  - group h: `remove_calculated_field` on a set and on a parameter names both tools; on a database
    field names `modify_field`.
  - group j: `modify_calculated_field` on a set, group, parameter and bin names the four tools.
- Update existing tests (`tests/tools/test_calc_fields.py`, `tests/tools/test_calc_field_modify.py`).
- Slow or integration tests: none.
