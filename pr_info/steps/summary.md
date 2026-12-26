# Summary – #167: `mode: "all"` worksheet filter shows a filter box

## Goal

`tableau_add_worksheet_filter` with `mode: "all"` writes the filter but no filter card, so
Tableau opens the sheet without a filter box. After this change:

- `mode: "all"` also writes the filter card in the sheet's `<window>` and a `<slices>` entry in
  the sheet's `<view>`.
- Removing or replacing that filter removes its card and slice entry, so no box points to
  nothing.
- The "quick filter" wording is corrected.

Target XML, as Tableau Public 2026.3.3 saves it after "Show Filter" (`DS` = datasource name):

```xml
<!-- window: last child of <cards>, after the left and top edges -->
<edge name='right'>
  <strip size='160'>
    <card param='[DS].[none:Region:nk]' type='filter' />
  </strip>
</edge>

<!-- view: directly before <aggregation> -->
<slices>
  <column>[DS].[none:Region:nk]</column>
</slices>
```

The card's `param`, the `<slices>` column and the filter's `column` are the same reference,
taken from the stored `<filter>` element, never from the caller's input.

## Design changes

### Card helpers become shared (`worksheet_xml.py`)

The legend card helpers of `tools/encodings.py` move to `worksheet_xml.py` under neutral names.
Tool modules may not import each other (`.importlinter`), so this is the only way for the filter
tools and `tableau_set_legend` to use the same code.

| Old (`tools/encodings.py`) | New (`worksheet_xml.py`) |
|---|---|
| `_legend_cards(cards, legend_type, column)` | `_find_cards(cards, card_type, param)` |
| `_add_legend_card(cards, legend_type, column)` | `_add_right_card(cards, card_type, param, pane_spec_id=None)` |
| `_remove_legend_cards(matches)` | `_remove_cards(matches)` |

The legend passes `pane_spec_id="0"`. The filter card passes nothing, so it has no
`pane-specification-id`.

### `_remove_same_field_filters` moves to `worksheet_xml.py`

`tools/filters_worksheet.py` is at the 600-line limit. Moving this helper makes room. It now
returns the column references it removed, so the two add tools can clean up the filter box of a
replaced filter whose reference differs.

### Two new filter box helpers (`worksheet_xml.py`)

- `_show_filter_box(root, ws_name, view, column)`: adds the card and the slice entry, each only
  when missing.
- `_remove_filter_box(root, ws_name, view, column)`: removes the card and the slice entry of that
  exact reference, and `<slices>` itself with its last entry. Nothing else is removed.

Design decisions (KISS):

- **`<slices>` placement:** directly before `<aggregation>`, else appended at the end of the
  view. The schema requires `<aggregation>`, so no new order tuple is needed. `_VIEW_PRECEDING`
  is not used for it, because it stops before `single-value-per-nest-shelf-sorts`.
- **Window:** `_show_filter_box` gets the window through `_worksheet_window`. It matches by
  class and name and creates a missing window, as `tableau_set_legend` does. A window without
  `<cards>` gets a `<cards>` as its first child. `_remove_filter_box` only looks the window up
  by class and name and never creates one; without a window it skips the card cleanup.
- **Which filters:** only `mode: "all"` shows a box. Include, exclude, quantitative and relative
  date filters never do. There is no new parameter.
- **Replacing:** the same reference keeps its card and slice entry, also when `include` or
  `exclude` replaces `all`. A different reference (e.g. `:ok` becomes `:qk`) loses them.

### Unchanged

- Dashboard filter zones.
- `tests/tool_snapshot.json`.
- The `<slices>` of other filter modes and of the Measure Names filter.
- `xml_order.py`.

## Files

### Modified

| File | Change |
|---|---|
| `src/tableau_local_mcp/worksheet_xml.py` | gets the card helpers, `_remove_same_field_filters` and the filter box helpers |
| `src/tableau_local_mcp/tools/encodings.py` | drops the three legend helpers; imports the shared ones |
| `src/tableau_local_mcp/tools/filters_worksheet.py` | drops `_remove_same_field_filters`; shows or removes the filter box; wording |
| `docs/architecture/architecture.md` | `worksheet_xml.py` entry lists card helpers (step 1) and filter box helpers (step 3) |
| `tests/schema_cases/cases_filters.py` | schema cases for `mode: "all"`, `all` next to a shelf sort, and removing that filter |

### Created

| File | Content |
|---|---|
| `tests/tools/test_filter_box.py` | tests of the filter card and `<slices>` entry: add, replace, remove, windows, duplicate, reply |

`tests/tools/test_filters_worksheet.py` is close to the file-size limit and gets no new tests.

## Steps

1. [step_1.md](./step_1.md) – Move the card helpers and `_remove_same_field_filters` to
   `worksheet_xml.py` (refactor, no behaviour change).
2. [step_2.md](./step_2.md) – `mode: "all"` writes the filter card and the slice entry; wording;
   schema cases.
3. [step_3.md](./step_3.md) – Removing and replacing a filter removes its card and slice entry.
