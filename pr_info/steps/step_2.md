# Step 2: legend clean-up when an encoding is removed or replaced

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_2.md`) of issue
#236 with TDD: write the tests first, then the code, then make all checks pass. One commit.
Step 1 is done: `legend_xml.py` exists and `tableau_add_dashboard_filter` places legends.

## WHERE

- `src/tableau_local_mcp/tools/encodings.py` (the only source file)
- new `tests/tools/test_encoding_legends.py` (the clean-up tests)
- `tests/schema_cases/cases_marks.py`, `tests/schema_cases/reply_cases_marks.py`,
  `tests/reply_snapshot.json`

## WHAT

```python
def _drop_legends(
    root: etree._Element, ws: etree._Element, tag: str, old_refs: list[str]
) -> tuple[list[str], list[str]]: ...
```

Returns the board labels of the removed zones (for `_board_zones_note`) and the repair notes of
`_remove_board_zones`. Does nothing for a tag outside `_LEGEND_TYPES`.

## HOW

- imports: `_remove_board_zones`, `_board_zones_note` from `dashboard_xml`;
  `_find_worksheet_window` from `worksheet_xml` (`_find_cards`, `_remove_cards` are already
  imported); `_LEGEND_TYPES` from `legend_xml`
- `tableau_add_encoding`: in the non-repeatable branch, collect `e.get("column", "")` of the
  elements in `same` before removing them; call `_drop_legends` after the new element is in.
  Labels stay `destructive=False`.
- `tableau_remove_encoding`: collect `enc.get("column", "")` from every element actually removed
  (the current form and the old `<encoding attr=…>` form, which also stored its field in `column`);
  call `_drop_legends` once after the loop.
- both replies add `_also("removed", [_board_zones_note(labels, "legend")])` and the repair notes,
  as `tableau_remove_worksheet_filter` does.

## ALGORITHM

```
if tag not in _LEGEND_TYPES: return [], []
left = {e.get("column") for e in ws.findall(f".//pane/encodings/{tag}")}
win = _find_worksheet_window(root, name); cards = win.find("cards") if win is not None else None
for ref in dict.fromkeys(old_refs) if ref and ref not in left:
    if cards is not None: _remove_cards(_find_cards(cards, tag, ref))
    labels, notes += _remove_board_zones(root, f"{tag}-legend", ref, name=name)
return labels, notes
```

## DATA

- reply, for example: `Removed color from 'Sheet 1'. Also removed: legend from dashboard 'D'.`
- `Replaced color shape:… on 'Sheet 1'. Also removed: legend from dashboard 'D'.`

## TESTS

Write first, in new `tests/tools/test_encoding_legends.py` (the clean-up belongs to
`tools/encodings.py`; `tests/tools/test_dashboard_legend.py` keeps only the placing tests of step 1):

- remove color → its legend zones go from a dashboard, a story and a phone layout, the reply names
  the boards, and the sheet's own colour legend card (shown with `tableau_set_legend`) goes too
- replace color with another field → the old legend goes; the new field's legend is not switched on
- show the colour legend card with `tableau_set_legend`, then replace the colour field with
  `tableau_add_encoding` → the sheet's legend card for the old field is gone
- add the same field again → the legend stays
- a second pane still has the old field on color → the legend stays
- the old `<encoding attr='color' column='…'>` form removed → its legend goes
- size and shape work the same; removing label or tooltip leaves legends alone
- another sheet's legend on the same field stays
- a removed legend that filled its container: the repair note is in the reply

Also:

- `tests/schema_cases/cases_marks.py`: case `remove_encoding-color_with_legend` with a setup that
  adds Sheet 1's colour legend to `Dash`; xpath `not(//zone[@type-v2='color'])`
- `tests/schema_cases/reply_cases_marks.py`: one reply line for remove and one for replace with a
  legend; regenerate `tests/reply_snapshot.json` (`UPDATE_REPLY_SNAPSHOT=1`), review, rerun

Slow or integration tests: none.
