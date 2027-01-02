# Step 6: nothing to remove (group e)

## LLM prompt

> Implement step 6 of issue #268. Read `pr_info/steps/summary.md` and `pr_info/steps/step_6.md`.
> Write the tests first, then extend the messages. Finish with the project's checks passing.

## WHERE / WHAT

One message per tool, used both for "there is nothing" and for "no match":

| File | Message |
|---|---|
| `tools/filters_worksheet.py` | `No matching filters found. list_filters shows the filters.` |
| `tools/filters_datasource.py` | `No matching datasource filters found. list_filters shows the filters.` |
| `tools/sorts.py` | `No matching sorts found. describe_workbook with sheet_name shows the sorts.` |
| `tools/annotations.py`, reference lines | `No reference lines found to remove. describe_workbook with sheet_name shows the reference lines and their ids.` |
| `tools/annotations.py`, annotations | `No matching annotations found. Annotations on '<sheet>': 'a', 'b'.` (`none` without annotations) |

No tool lists annotations, so their message lists the existing texts.

## HOW

In each tool, put the message in a local variable and use it for the `nothing=` argument of
`_removal_target` and for **every** `raise ToolFailure` of that message, before or after that
call. This applies to all five messages. In `tools/sorts.py` there are two raises besides
`nothing=`, one of them for `view is None` before `_removal_target`, so define the variable above
it. `models_common.py` is unchanged.

## ALGORITHM (annotations)

```
listed = ", ".join(f"'{t}'" for t in texts.values()) or "none"
nothing = f"No matching annotations found. Annotations on '{sheet}': {listed}."
```

## DATA

Same `ToolFailure`, longer text.

## TESTS

- `tests/test_next_steps.py`: group e, parametrized over the five removals; for annotations one
  case with a text that doesn't match (the existing texts are listed).
- Update existing tests (`tests/tools/test_remove_all.py` and others; search for `No matching` and
  `No reference lines`).
- Slow or integration tests: none.
