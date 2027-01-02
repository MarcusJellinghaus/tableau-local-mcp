# Step 9: comma in a name (i) and the other errors of j

## LLM prompt

> Implement step 9 of issue #268. Read `pr_info/steps/summary.md` and `pr_info/steps/step_9.md`.
> Write the tests first, then change the messages. Finish with the project's checks passing.

## WHERE / WHAT

**i: name the other way first, then renaming.** Here the second sentence of the message is
replaced.

| File | New ending |
|---|---|
| `action_xml.py` (`…so the action cannot leave it out.`) | `Make it a target; rename it only if the user asks.` |
| `action_fields.py` (`…so a highlight cannot name it.`) | `Leave it out of highlight_fields, or omit highlight_fields for all shared fields; rename it only if the user asks.` |

The comma check of a sheet rename ("Choose a name without a comma.") stays.

**j: append a next step.**

| File | Message | Add |
|---|---|---|
| `tools/groups_bins.py` | `'X' is not a group.` | `list_fields shows the groups.` |
| `tools/field_properties.py` | `'X' is not a bin.` | `list_fields shows the bins.` |
| `parameter_action.py` | `…The action takes its value from every source sheet.` | `Add it with modify_shelves or add_mark_property.` |
| `dashboard_xml.py` | `…place it on the dashboard first.` | `…place it on the dashboard first with add_dashboard_item.` |
| `tools/actions.py` | `… worksheet 'X' is not on dashboard 'D'.` | `Add it with add_dashboard_item.` |
| `xml_helpers.py` | `Unknown datasource X in Y.` | `describe_workbook shows the names.` |
| `value_places.py` | `…change or remove it first.` (both places) | see below |

## ALGORITHM (`value_places.py`)

```python
def _next_step(place: _Place) -> str:   # added after "change or remove it first."
    if place.owner.startswith("set "):   " Use modify_set."
    if place.owner.startswith("sheet "): " Use add_worksheet_filter or remove_worksheet_filter."
    return ""                            # other owners stay as they are
```

Used by `_empty_text` and by the range error in `_follow_labels`.

## HOW

`xml_helpers.py` must stay at 600 lines or fewer.

## DATA

Same `ToolFailure`, longer text.

## TESTS

- `tests/test_next_steps.py`:
  - group i: one test for each of the two messages.
  - group j: parametrized over the rows above; for `value_places` a set and a worksheet filter.
- Update existing tests that compare these messages (search for `comma`, `is not a`,
  `remove it first`, `is not on`, `isn't on`, `Unknown datasource`).
- Slow or integration tests: none.
