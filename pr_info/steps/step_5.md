# Step 5: set, dashboard item or container not found (group d)

## LLM prompt

> Implement step 5 of issue #268. Read `pr_info/steps/summary.md` and `pr_info/steps/step_5.md`.
> Write the tests first, then extend the messages. Finish with the project's checks passing.

## WHERE / WHAT

- `tools/sets.py`, `remove_set`: list the set names as `modify_set` does:
  `Set 'X' not found in datasource 'D'. Sets: a, b` (`Sets: none` without sets).
- `describe_workbook with sheet_name shows the items and their ids.` appended to:
  - `tools/dashboard_items.py`: `Item '…' not found on dashboard '…'.` (remove)
  - `tools/dashboard_item_modify.py`: `Item '…' not found on dashboard '…'.` (modify; the sentence
    goes after the existing `Available:` line)
  - `dashboard_xml.py`: `Item '…' not found on '…'.` (unknown `container_id`)

## HOW

`remove_set` uses the same `_sets` and `_names` helpers that `modify_set` already imports.

## ALGORITHM / DATA

None. Same `ToolFailure`, longer text.

## TESTS

- `tests/test_next_steps.py`: group d, one parametrized test for `remove_set`,
  `remove_dashboard_item`, `modify_dashboard_item` and an unknown `container_id` of
  `add_dashboard_item`.
- Update existing tests that compare these messages.
- Slow or integration tests: none.
