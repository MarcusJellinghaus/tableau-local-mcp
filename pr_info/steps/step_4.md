# Step 4: Hint for long notes

## LLM prompt

Read `pr_info/steps/summary.md` and this file. Implement step 4 only, then make all checks
pass. One commit. Step 3 is done; it made room in the tool list for this sentence.

## WHERE

- `src/tableau_local_mcp/tools/annotations.py` — `description=` of `tableau_add_annotation`
- `tests/description_snapshot.json` — regenerated

## WHAT

```python
description=(
    "Add an area note to a worksheet at the Rows/Columns values given. "
    "The box doesn't grow: give long text a wider range."
),
```

Nothing is refused; the note's box is not changed.

## HOW

Regenerate the description snapshot with `UPDATE_TOOL_SNAPSHOT=1` on
`tests/test_tool_snapshot.py`, review the diff (only this description changes), then rerun
without the variable.

Precondition: `test_tool_list_size_budget` passes with the new sentence. If it fails, do not
raise `TOOL_LIST_LIMIT`: write one line to `pr_info/.blocked.txt` and stop.

## DATA

None.

## TESTS

No new test. Existing guards: `test_descriptions_match_snapshot`,
`test_tool_list_size_budget`.

Slow or integration tests: none.
