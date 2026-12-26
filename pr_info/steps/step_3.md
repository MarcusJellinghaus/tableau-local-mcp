# Step 3 – Removing and replacing a filter removes its card and slice entry

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_3.md`. Steps 1 and 2 are
> done: `_show_filter_box` writes the filter card and the `<slices>` entry for `mode: "all"`.
> Test first: add the removal and replacement tests to `tests/tools/test_filter_box.py` and the
> removal schema case, then add `_remove_filter_box` to `worksheet_xml.py`, make
> `_remove_same_field_filters` return the references it removed, and call `_remove_filter_box`
> from `tableau_remove_worksheet_filter`, `tableau_add_worksheet_filter` and
> `tableau_add_relative_date_filter`. Produce exactly one commit.

## WHERE

- `src/tableau_local_mcp/worksheet_xml.py`: new `_remove_filter_box`; `_remove_same_field_filters`
  returns `list[str]`.
- `src/tableau_local_mcp/tools/filters_worksheet.py`: three call sites.
- `tests/tools/test_filter_box.py`: more tests.
- `tests/schema_cases/cases_filters.py`: one more case.
- `docs/architecture/architecture.md`: the `worksheet_xml.py` bullet also names showing and
  removing a filter's filter box (card and `<slices>` entry).

## WHAT

```python
# worksheet_xml.py
def _remove_filter_box(
    root: etree._Element, ws_name: str, view: etree._Element, column: str
) -> None:
    """Remove the filter card and the <slices> entry of exactly ``column``; nothing else."""

def _remove_same_field_filters(view: etree._Element, column_ref: str) -> list[str]:
    """... Returns: the ``column`` of each removed filter."""
```

## HOW

`tableau_add_worksheet_filter` and `tableau_add_relative_date_filter` (`column` is
`qualified_ref` or `qualified`, which the new filter's `column` holds):

```python
for old in _remove_same_field_filters(view, column):
    if old != column:
        _remove_filter_box(root, params.worksheet_name, view, old)
```

The same reference keeps its box, also when `include` or `exclude` replaces `all`. In
`tableau_add_worksheet_filter`, the step 2 call for `mode == "all"` stays after this loop.

`tableau_remove_worksheet_filter`, in the loop over matching filters, before removing a filter:

```python
_remove_filter_box(root, params.worksheet_name, parent, filt.get("column", ""))
```

`parent` is the filter's parent, the `<view>`.

## ALGORITHM

```
# lookup only, never creates a window (not _worksheet_window)
win = next((w for w in root.findall("./windows/window[@class='worksheet']")
            if w.get("name") == ws_name), None)
cards = win.find("cards") if win is not None else None
if cards is not None: _remove_cards(_find_cards(cards, "filter", column))
slices = view.find("slices")
if slices is not None:
    remove each slices/column whose text == column
    if len(slices) == 0: view.remove(slices)
```

## DATA

`_remove_filter_box` matches the window by class and name and never creates one: creating a
window is allowed only on the add path (issue Decision 9). Without a window it skips the card
cleanup and still cleans `<slices>`. This covers removing include, exclude and range filters and a
relative date filter replacing an `:ok` filter on a sheet without a window.

`_remove_same_field_filters` returns the removed filters' `column` values, possibly with
duplicates and possibly empty. `_remove_filter_box` returns `None`; it doesn't fail when nothing
matches.

## TESTS

Add to `tests/tools/test_filter_box.py`. Build the starting state with the tools on `BASE_TWB`.
Where a test needs a second filter box, put `all` on Region and on Order Date of Sheet 1.

1. Remove one: with boxes for Region and Order Date and a colour legend,
   `tableau_remove_worksheet_filter(field_name="Region")` removes only Region's card and slice
   entry. Order Date's card and slice entry, the legend card and the left and top standard cards
   stay.
2. Remove all (no `field_name`), with boxes for Region and Order Date and a legend: no
   `card[@type='filter']` and no `<slices>` remain; the legend stays on the right edge.
3. Cards and slice entries of other fields stay: add a `card[@type='filter']` and a
   `slices/column` for a reference no filter uses (text edit or lxml) next to Region's box. After
   removing all filters, both stay.
4. `all` on Region, then `include` with `values=["East"]` on Region: the card and the slice entry
   stay (same reference).
5. `all` on Order Date (reference `...[none:Order Date:ok]`), then `tableau_add_relative_date_filter`
   on Order Date (`...[none:Order Date:qk]`): the `:ok` card and slice entry are gone, `<slices>`
   is removed, and no card for `:qk` is written.
6. A sheet without a window (remove Sheet 1's `<window>` from the text): add an `include` filter
   on Region, then `tableau_remove_worksheet_filter` on Region. Afterwards the workbook has no
   `window[@class='worksheet'][@name='Sheet 1']`, so no new window or tab. Second case on the
   same windowless text: an `include` filter on Order Date (`...[none:Order Date:ok]`, e.g.
   `values=["#2024-01-01#"]`), then `tableau_add_relative_date_filter` on Order Date
   (`...[none:Order Date:qk]`): the `:ok` filter is replaced, and the workbook still has no
   `window[@class='worksheet'][@name='Sheet 1']`.

Schema case in `tests/schema_cases/cases_filters.py`:

- `remove_worksheet_filter-filter_box`: setup adds `mode: "all"` on Region of Sheet 1; the call
  removes the Region filter. xpath:
  `//worksheet[@name='Sheet 1']/table/view[not(slices)][not(filter)]`. The schema check confirms
  that an empty `<slices>` is not left behind.

Also check that `tests/tools/test_filters_worksheet.py` and
`tests/tools/test_filters_worksheet_failures.py` still pass; their fixtures have no windows, and
removing or replacing a filter must not add one.

Slow or integration tests: none.
