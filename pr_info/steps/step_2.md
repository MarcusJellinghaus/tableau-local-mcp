# Step 2: name already taken (includes group g)

## LLM prompt

> Implement step 2 of issue #268. Read `pr_info/steps/summary.md` and `pr_info/steps/step_2.md`.
> Write the tests first, then add the sentences. Finish with the project's checks passing.

## WHERE / WHAT

Append one sentence to each existing message:

| File | Message | Add |
|---|---|---|
| `xml_helpers.py`, `_check_sheet_name` | `A {kind} named '{existing}' already exists.` | `Choose another name; don't rename the existing one unless the user asks.` |
| `tools/parameters.py` | `Parameter '…' already exists.` | `To change it, use modify_parameter.` |
| `tools/actions.py` | `An action named '…' already exists.` | `Choose another name.` |
| `tools/workbook.py` | `Datasource '…' already uses the name '…'.` | `Choose another name.` |
| `tools/groups_bins.py` | `A group '…' already exists in '…'.` | `To merge them, use move_members.` |

Calculated fields and sets already name a next step: leave them.

## HOW

- `xml_helpers.py` has 596 of 600 lines. Wrapping the message adds lines, and step 9 adds a few
  more. Shorten docstrings in this file so that it ends this step at 595 lines or fewer.

## ALGORITHM / DATA

None. Same `ToolFailure`, longer text.

## TESTS

- `tests/test_next_steps.py` (new):
  - "already exists" in full for creating and for renaming a worksheet and a dashboard
    (`create_worksheet`, `modify_worksheet` with `new_name`, `create_dashboard`,
    `modify_dashboard` with `new_name`), parametrized.
  - group g: one parametrized test for parameter, action, data source and group label.
  - Use the fixtures of `tests/conftest.py` and `pytest.raises(ToolFailure, match=...)`.
- Update existing tests that compare these messages (search `tests/` for `already`; see also
  `tests/sheet_name_clash.py`).
- Slow or integration tests: none.
