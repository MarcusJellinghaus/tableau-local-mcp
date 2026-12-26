# Step 2 – `mode: "all"` writes the filter card and the slice entry

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_2.md`. Step 1 is done: the
> card helpers `_find_cards`, `_add_right_card` and `_remove_cards` live in `worksheet_xml.py`.
> Test first: create `tests/tools/test_filter_box.py` and the schema cases, then add
> `_show_filter_box` to `worksheet_xml.py` and call it from `tableau_add_worksheet_filter` for
> `mode: "all"`, and correct the "quick filter" wording. Removal and replacement are step 3 – do
> not touch them here. Produce exactly one commit.

## WHERE

- `src/tableau_local_mcp/worksheet_xml.py`: new `_show_filter_box`.
- `src/tableau_local_mcp/tools/filters_worksheet.py`: call site and wording.
- `tests/tools/test_filter_box.py`: new.
- `tests/schema_cases/cases_filters.py`: new cases.

## WHAT

```python
# worksheet_xml.py
def _show_filter_box(
    root: etree._Element, ws_name: str, view: etree._Element, column: str
) -> None:
    """Show the filter card of ``column`` on the sheet and add it to the view's <slices>."""
```

## HOW

In `tableau_add_worksheet_filter`, after `_insert_after_last(view, filt, _VIEW_PRECEDING)`:

```python
if mode == "all":
    _show_filter_box(root, params.worksheet_name, view, filt.get("column", ""))
```

The reference comes from the stored filter, not from the caller's input.

Wording in `filters_worksheet.py`:

| Place | New text |
|---|---|
| `_categorical_filter` return for `all` | `"all values, filter box shown on the sheet"` (the reply then reads `**Filter:** all values, filter box shown on the sheet`) |
| comment above the `all` branch | `# All values; the tool shows the filter box for this mode` |
| tool docstring bullet | `- Categorical all: keep all values and show a filter box on the sheet` |
| `mode` field description | `'all' (keep all values, show a filter box on the sheet)` instead of `'all' (show all - quick filter)` |

`tests/tool_snapshot.json` does not store descriptions and stays unchanged.

## ALGORITHM

```
win = _worksheet_window(root, ws_name)            # creates a missing window
cards = win.find("cards")
if cards is None: cards = new <cards> inserted at index 0 of win
if not _find_cards(cards, "filter", column): _add_right_card(cards, "filter", column)
slices = view.find("slices")
if slices is None: slices = new <slices>, before <aggregation> if present, else appended to view
# explicit `is None`: an lxml element without children is falsy, so `or` would duplicate
# an existing empty <cards/> or <slices/>
if column not in [c.text for c in slices.findall("column")]: append <column>column</column>
```

## DATA

- Window: `<edge name='right'><strip size='160'><card param='{column}' type='filter' /></strip></edge>`.
  The card has no `pane-specification-id`. The edge is reused when it exists, e.g. with a legend
  on it, and each card gets its own new strip.
- View: `<slices><column>{column}</column></slices>` directly before `<aggregation>`.

## TESTS

Create `tests/tools/test_filter_box.py`. Use `BASE_TWB` from `schema_cases.schema_case`: Sheet 1
has Region on rows, a colour encoding on Region and a window with standard cards. Also use the
`write_twb` and `run_tool` fixtures and `state.context.workbooks[_check_path(...)]` to read the
tree, as `tests/tools/test_encodings.py` does. Assert the card and `<slices>` directly; the
schema doesn't check card attributes.

1. `all` on Region of Sheet 1 writes exactly one `card[@type='filter']` with
   `param='[federated.sales].[none:Region:nk]'`, no `pane-specification-id`, in a
   `strip[@size='160']` of `edge[@name='right']`. The right edge is the last child of `<cards>`.
   The view has exactly one `slices/column` with that text, and `<slices>` is directly before
   `<aggregation>`. The card's `param`, the slice text and the filter's `column` are equal.
2. `all` twice: still one card and one slice entry.
3. Parametrized: include, exclude, quantitative range and `tableau_add_relative_date_filter`
   write no `card[@type='filter']` and no `<slices>`.
4. The view contains `<single-value-per-nest-shelf-sorts />` before `<aggregation>` (insert it
   by text replacement on `BASE_TWB`): `<slices>` lands after it and directly before
   `<aggregation>`.
5. A legend on the right first (`tableau_set_legend` color, Sheet 1), then `all`: one right edge
   with two strips; the legend keeps `pane-specification-id='0'`; the filter card has none.
6. A window without `<cards>` (remove `<cards>` of Sheet 1's window from the text): `all` creates
   `<cards>` as first child of the window, holding the filter card.
7. A sheet without a window (remove Sheet 1's `<window>` from the text): `all` creates the window
   with the standard cards plus the filter card.
8. `all` on Sheet 1, then `tableau_duplicate_worksheet` to "Sheet 3": the copy's window and view
   both hold the card and the slice entry.
9. The reply contains `**Filter:** all values, filter box shown on the sheet` and no
   "quick filter".

Schema cases in `tests/schema_cases/cases_filters.py` (run by
`tests/schema_cases/test_schema_cases.py`):

- `add_worksheet_filter-all`: `mode: "all"` on Region of Sheet 1. xpath:
  `//worksheet[@name='Sheet 1']/table/view/slices[column='[federated.sales].[none:Region:nk]']`.
- `add_worksheet_filter-all_after_shelf_sort`: the same with `prepare` inserting
  `<single-value-per-nest-shelf-sorts />` before Sheet 1's `<aggregation>`. Use `_replace_once`
  from `schema_case.py` on Sheet 1's part of the text; `<aggregation value='true' />` occurs in
  both sheets. Same xpath. The schema rejects a wrong order, which is the order check.

Slow or integration tests: none.
