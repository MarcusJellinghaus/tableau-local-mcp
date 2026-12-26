# Step 4: `tableau_modify_set` for Top N sets

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_4.md` only.
> Write the tests first, then add `new_top_n`, `new_top_direction` and `new_top_by_field`
> to `ModifySetInput` and the Top N path to `tableau_modify_set`. Update the tool snapshot
> and the tool list limit in the same commit. Run the project's checks and make one commit.

## WHERE

- `src/tableau_local_mcp/tools/sets.py`
- `tests/tools/test_set_modify.py`
- `tests/schema_cases/cases_datasource.py`
- `tests/tool_snapshot.json`, `tests/test_mcp_client.py` (`TOOL_LIST_LIMIT`)

## WHAT

```python
# new fields of ModifySetInput, all without a default value:
new_top_n: int | None = Field(default=None, ge=1, description="New number of members of a Top N set")
new_top_direction: str | None = Field(default=None, description="'top' or 'bottom' (Top N sets)")
new_top_by_field: str | None = Field(default=None, description="New field to rank by (Top N sets)")

def _change_top_n(ds, group, params) -> list[str] | str: ...
    # reply lines, or an "Error: …" text; changes only end/count and order/expression
```

The docstring gets half a sentence about Top N: number, direction and ranking field.

## HOW

- `given` in `tableau_modify_set` now covers all six change inputs.
- Before the workbook is parsed, `new_top_direction` must be `top` or `bottom`, otherwise:
  `Error: new_top_direction must be 'top' or 'bottom', not '…'.`
- The wrong-kind check works both ways. The error names only the given inputs of the other
  kind, never inputs that are valid for that set:
  - A manual form with Top N inputs is an error that names all given Top N inputs.
  - A "top" form with member inputs is the error that step 3 already has; it names only the
    given member inputs (`add_members`, `remove_members`, `new_members`), not the Top N ones.
- Form "top" → `_change_top_n`. The manual forms → `_change_members`, as before.

## ALGORITHM

```
end = group.find("groupfilter"); order = end.find("groupfilter[@function='order']")
lines = []
new_top_by_field → col = _find_column_in_ds(ds, name, ignore_case=True); None → Error
  new_expr = _ranking_expression(col); differs → order.set("expression", …), "- Ranked by: old → new"
new_top_n differs from end count → end.set("count", str(n)), "- Count: old → new"
new_top_direction differs from end's "end" → end.set("end", …), "- Direction: old → new"
no line → "nothing changed" (not stored)
```

- Every lookup and check runs before the first `set`.
- `direction='DESC'`, `units`, `level-members` and every other attribute stay as they are.

## DATA

```
Changed set 'Top' in 'Sales':
- Count: 5 → 10
- Direction: top → bottom
- Ranked by: SUM([Amount]) → [Calculation_1]

**Important:** Call `tableau_save_workbook` to persist.
```

## Bookkeeping in the same commit

- Regenerate `tests/tool_snapshot.json` (`UPDATE_TOOL_SNAPSHOT=1`), check that the diff
  holds only the three new fields, rerun without the variable.
- Raise `TOOL_LIST_LIMIT` by the measured growth × 1.05, rounded up to 100.
- `tests/schema_cases/cases_datasource.py`: case `modify_set-top_n`.
  - Setup: an `add_set` "Top" on Region, `top_n` 5 by Amount.
  - Args: `{"set_name": "Top", "new_top_n": 10, "new_top_by_field": "Profit Ratio"}`.
  - XPath: `count='10'`, `end='top'`, order expression `[Calculation_1]`.

## TESTS

In `tests/tools/test_set_modify.py`:

- Each Top N value alone: `count`, `end`, the `order` expression.
  - A measure ranks as `SUM(…)`, a calculated field as itself.
  - The other attributes are unchanged.
- A "bottom" set (`end='bottom'`, `direction='DESC'`) stays bottom when only `new_top_n`
  changes.
- Values equal to the current ones: "nothing changed", the tree is not stored.
- Errors, workbook unchanged:
  - unknown `new_top_by_field`
  - `new_top_direction='up'`
  - a manual set given `new_top_n` and `new_top_by_field`: both are named
  - a Top N set given `add_members` and `new_top_n`: the error names `add_members` and not
    `new_top_n`
  - a Top N set without `order`
  - a Top N set with `units='percent'`

Also run: `tests/test_tool_snapshot.py`, `tests/test_mcp_client.py`,
`tests/schema_cases/test_schema_cases.py`. Slow or integration tests: none beyond these.
