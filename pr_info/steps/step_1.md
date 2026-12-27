# Step 1 — Manual sort stores `ASC` unless a direction is given (FILT-07)

## LLM prompt

Read `pr_info/steps/summary.md` and this file, then implement step 1 only: tests first,
then the code, then make all checks pass. One commit.

## WHERE

- `src/tableau_local_mcp/tools/sorts.py` — `AddSortInput.direction`, `tableau_add_sort`
- New test file `tests/tools/test_manual_sort_direction.py` (`tests/tools/test_sorts.py` is
  near the 600-line limit; reuse its fixtures and helpers)
- `tests/description_snapshot.json` (regenerated)

## WHAT

- No new function. In `tableau_add_sort`, after `direction` is validated:

```python
if params.sort_type == "manual" and "direction" not in params.model_fields_set:
    direction = "ASC"
```

- `AddSortInput.direction` description gets one sentence, e.g.
  `"Sort direction: 'ASC' or 'DESC'. It has no effect on a manual order."`
  The default stays `"DESC"` (the schema requires `direction`).

## HOW

The `<manual-sort>` element keeps getting `direction`; only its value changes when no
direction was passed. Natural and field sorts are unchanged.

## DATA

`<manual-sort column=… direction='ASC'><dictionary><bucket>"West"</bucket>…`

## TESTS

- `tests/tools/test_manual_sort_direction.py`:
  - manual sort without `direction` → stored `direction='ASC'`
  - manual sort with `direction='DESC'` → stored `DESC`
  - natural sort without `direction` → still `DESC`
- Regenerate `tests/description_snapshot.json` with `UPDATE_TOOL_SNAPSHOT=1`, review the
  diff, rerun without the variable; the tool list stays under `TOOL_LIST_LIMIT`. The
  1,544-character budget is shared across epic #195; if the added words don't fit, stop
  and ask the owner instead of raising the limit.
- Slow / integration: `tests/test_tool_snapshot.py`, `tests/test_mcp_client.py`.
