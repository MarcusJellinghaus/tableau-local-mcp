# Step 3: Stopping point in `tableau_get_field_dependencies`

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_3.md`). Implement
> step 3 only: add a test for the stopping point of `tableau_get_field_dependencies`, then
> call `_fit` from `reply_stop.py`. The content of the reply (#100) stays as it is. Finish
> with all checks passing and one commit.

## WHERE

- Modified: `src/tableau_local_mcp/tools/field_dependencies.py`
- New: `tests/tools/test_field_dependencies_stop.py` (`test_field_dependencies.py` has
  454 lines)

## WHAT

`tableau_get_field_dependencies` returns
`_fit(blocks, sep="\n\n", hint="datasource_name")`: one block per datasource that has the
field, and `datasource_name` is the parameter that narrows the reply.

## HOW

`from tableau_local_mcp.reply_stop import _fit`.

## ALGORITHM

```
blocks = [_format_block(...) for ds, elem in targets]   # unchanged
return _fit(blocks, sep="\n\n", hint="datasource_name")
```

## DATA

A reply below the stopping point is unchanged. A single block longer than the stopping
point is shown whole (#89's limit cuts it).

## TESTS

- A workbook with several datasources that each hold the field and use it in many
  places, so that the blocks together pass `STOP_CHARS`. Check that the reply ends with
  `N of M shown, filter by datasource_name` and that the shown blocks are complete.
- One field with a single block longer than `STOP_CHARS`: the block is shown whole and
  there is no closing line.

Slow or integration tests: none.
