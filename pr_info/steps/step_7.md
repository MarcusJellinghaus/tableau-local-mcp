# Step 7: a field must be on Color, Size or Shape first (group f)

## LLM prompt

> Implement step 7 of issue #268. Read `pr_info/steps/summary.md` and `pr_info/steps/step_7.md`.
> Write the tests first, then extend the messages. Finish with the project's checks passing.

## WHERE / WHAT

| File | New message |
|---|---|
| `legend_xml.py` | `Worksheet 'S' has no field on color. Add one with add_mark_property.` |
| `tools/color_palette.py` | `Worksheet 'S' has no field on Color; add one with add_mark_property first.` |
| `tools/themes.py` | `No targeted worksheet has a field on Color for mark_palette; add one with add_mark_property.` |
| `tools/encodings.py`, `remove_mark_property` | `No field on mark property 'x' of worksheet 'S'. describe_workbook with sheet_name shows the mark properties.` |

## HOW

Literal text only; `legend_xml` needs no new import. The first message also serves
`modify_legend`, `add_dashboard_item` (legend) and the layout's legend node.

## ALGORITHM / DATA

None. Same `ToolFailure`, longer text.

## TESTS

- `tests/test_next_steps.py`: group f, one parametrized test for `modify_legend`,
  `modify_color_palette`, `modify_workbook_format` (`mark_palette`) and `remove_mark_property`.
- Update existing tests that compare these messages.
- Slow or integration tests: none.
