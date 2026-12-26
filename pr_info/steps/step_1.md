# Step 1 – Move the card helpers and `_remove_same_field_filters` to `worksheet_xml.py`

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_1.md`. This step is a pure
> refactor: move the three legend card helpers from `tools/encodings.py` and
> `_remove_same_field_filters` from `tools/filters_worksheet.py` into `worksheet_xml.py`, with
> the neutral names below, and update the callers and the architecture doc. Behaviour does not
> change; the existing tests are the tests of this step. Produce exactly one commit.

## WHERE

- `src/tableau_local_mcp/worksheet_xml.py`: receives the helpers.
- `src/tableau_local_mcp/tools/encodings.py`: the definitions of `_legend_cards`,
  `_add_legend_card` and `_remove_legend_cards` are deleted; `tableau_set_legend` imports the new
  names.
- `src/tableau_local_mcp/tools/filters_worksheet.py`: the definition of
  `_remove_same_field_filters` is deleted and imported from `worksheet_xml`.
- `docs/architecture/architecture.md`: the `worksheet_xml.py` bullet adds "cards on the
  window's edges, replacing same-field filters".

## WHAT

```python
# worksheet_xml.py
def _find_cards(
    cards: etree._Element, card_type: str, param: str
) -> list[etree._Element]: ...

def _add_right_card(
    cards: etree._Element,
    card_type: str,
    param: str,
    pane_spec_id: str | None = None,
) -> None: ...

def _remove_cards(matches: list[etree._Element]) -> None: ...

def _remove_same_field_filters(view: etree._Element, column_ref: str) -> None: ...
```

- `_find_cards`: body of `_legend_cards`, comparing `type` and `param`.
- `_add_right_card`: body of `_add_legend_card`. It sets `pane-specification-id` only when
  `pane_spec_id` is not None, then `param`, then `type`. The legend's attribute order stays
  `pane-specification-id`, `param`, `type`.
- `_remove_cards`: body of `_remove_legend_cards`, unchanged.
- `_remove_same_field_filters`: moved unchanged. Its return value changes in step 3.
- Docstrings name the card generally (legend or filter card), not the legend only.
- Update the module docstring of `worksheet_xml.py` to mention cards.

## HOW

- `encodings.py`: add `_add_right_card`, `_find_cards` and `_remove_cards` to the existing
  `from tableau_local_mcp.worksheet_xml import (...)`. In `tableau_set_legend`:
  - `_find_cards(cards, legend_type, column)`
  - `_add_right_card(cards, legend_type, column, pane_spec_id="0")`
  - `_remove_cards(matches)`
- `filters_worksheet.py`: `from tableau_local_mcp.worksheet_xml import _TABLE_ORDER,
  _add_dependencies, _remove_same_field_filters`.
- No other module references the old names (`tests/tools/test_encodings.py` has its own local
  `_legend_cards` test helper; leave it).

## ALGORITHM

None (moved code).

## DATA

Unchanged: `_find_cards` returns the matching `<card>` elements; the others return `None`.

## TESTS

- Test files: no new tests. The existing `tests/tools/test_encodings.py` (legend show and hide),
  `tests/tools/test_filters_worksheet.py` (filter replacement) and `tests/schema_cases/` must pass
  unchanged.
- Slow or integration tests: none.
