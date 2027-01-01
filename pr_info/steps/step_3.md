# Step 3: add_mark_property names the old and the new field

## LLM prompt

> Read `pr_info/steps/summary.md` and `pr_info/steps/step_3.md`, then implement step 3 only.
> Write the tests first, then the code. Keep it minimal and leave the project's checks and
> tests passing.

## WHERE

- `src/tableau_local_mcp/tools/encodings.py`
- `README.md`
- `tests/tools/test_encoding_legends.py`, `tests/tools/test_tooltip_dimensions.py`,
  `tests/schema_cases/reply_cases_marks.py`, `tests/reply_snapshot.json`

## WHAT

No new function. In `add_mark_property` the flag `replaced: bool` becomes
`olds: list[str]`, the references the new one replaces.

## HOW

- Take `before = _tree_hash(tree)` (from `workbook_io`) before the pane is touched.
- Tooltip: `olds` holds the `none:` references actually removed or swapped, each once.
- Single-field shelves: when the shelf holds exactly `[ref]`, leave the element where it is.
  Removing and appending it would reorder the encodings and count as a change.
- `old_refs` still goes to `_drop_legends`.
- Label: when the pane already shows mark labels (a `mark-labels-show` format with value
  `true` in its mark style rule), don't call `_set_mark_labels(pane, True)`. It removes that
  format and appends it again at the end of the rule, which changes the tree when another
  format follows it.
- `No change` uses the message Detail and Tooltip have; nothing is stored. A call that still
  changes something (mark labels turned on) is stored and says `Added`.
- Update the docstring and the `add_mark_property` line of `README.md`. Regenerate the reply
  snapshot as `tests/schema_cases/test_reply_snapshot.py` describes.

## ALGORITHM

```
if single-field shelf and columns on it == [ref]: present = True
else (single-field): remove all; olds = removed columns other than ref and ""
if not present: add element
if label and mark labels not shown yet: turn them on
... legends, dependencies as before
if _tree_hash(tree) == before: return "No change: …"
head = "Replaced <prop> <olds> with <new> …" if olds else "Added <prop> <new> …"
```

## DATA

- `Replaced color none:Region:nk with none:Product:nk on 'Sheet 1'.`
- Several old references are joined with `, `, each in short form (`_short_ref`).
- `No change: 'Region' is already on the color shelf of 'Sheet 1'.`

## TESTS

- Replaced on color, size, shape, label, angle and tooltip names both fields.
- The same field again on a single-field shelf: `No change`, workbook unchanged, legend card
  and zone kept.
- The same label with mark labels off: labels turned on and stored.
- The same label again, with another `<format>` following `mark-labels-show` in the mark
  style rule: `No change`, workbook unchanged.
- Update the existing expected `Replaced …` replies of `add_mark_property`. Replies of other
  tools stay.

Slow or integration tests: `tests/schema_cases/test_reply_snapshot.py`,
`tests/schema_cases/test_schema_cases.py`.
