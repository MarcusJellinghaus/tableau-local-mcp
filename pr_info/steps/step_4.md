# Step 4: add_mark_property says that a legend is hidden

## LLM prompt

> Read `pr_info/steps/summary.md` and `pr_info/steps/step_4.md`, then implement step 4 only.
> Write the tests first, then the code. Keep it minimal and leave the project's checks and
> tests passing.

## WHERE

- `src/tableau_local_mcp/tools/encodings.py`
- `README.md`
- `tests/tools/test_encoding_legends.py`, `tests/tools/test_encodings.py`,
  `tests/schema_cases/reply_cases_marks.py`, `tests/reply_snapshot.json`

## WHAT

```python
def _hidden_legend_note(root: etree._Element, ws: etree._Element, tag: str, ref: str) -> str
```

## HOW

- Legends stay as they are; only the reply changes. `create_worksheet` is not changed.
- Call it after `_drop_legends`, for the `Added`, `Replaced` and `No change` replies of
  `add_mark_property`. In the first two it comes after `Also removed: …` and the repair
  notes.
- Uses `_LEGEND_TYPES`, `_find_worksheet_window`, `_find_cards`, all already imported.
- Update the docstring and `README.md`. Regenerate the reply snapshot.

## ALGORITHM

```
if tag not in _LEGEND_TYPES: return ""
cards = <cards> of the sheet's window, if there is a window
if cards has a card of this tag for ref: return ""
return f"The {tag} legend is hidden; modify_legend shows it."
```

## DATA

`Added color none:Region:nk on 'Sheet 2'. The color legend is hidden; modify_legend shows it.`

## TESTS

- Color, Size and Shape (parametrized): first field on a fresh sheet gets the note.
- A shown legend, then another field on Color: note.
- The same field again: note when hidden, none when the card is shown.
- Label, Detail, Tooltip and Angle never get it.
- Update existing exact replies that now carry the note.

Slow or integration tests: `tests/schema_cases/test_reply_snapshot.py`,
`tests/schema_cases/test_schema_cases.py`.
