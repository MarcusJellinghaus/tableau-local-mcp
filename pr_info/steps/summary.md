# Summary: Two measures on one shelf are placed side by side (#235)

## Problem

`_build_shelf` (`xml_helpers.py`) joins every field of a shelf with ` / `. Two measures on
Rows are therefore nested (`(Subsidiary / Revenue / Growth %)`) instead of getting one
axis each (`(Subsidiary / (Revenue + Growth %))`). `tableau_modify_worksheet` wraps the
stored shelf and nests again (`((Subsidiary / Revenue) / Growth %)`).

## The rule

- Neighbouring fields **with an axis** (continuous: `ci_type == "quantitative"`) are
  joined with ` + `; all other fields stay nested with ` / `. Rows and Columns alike.
- The given order is kept; only neighbours are joined. Nothing is reordered or refused.
- Only measures: one pair of brackets, `(A + B)`. The same measure twice: `(A + A)`.
- `tableau_create_combo_chart` keeps nesting its dimensions on Columns, also two
  continuous dates.
- `tableau_modify_worksheet` changes only the end of the stored shelf text. Adding
  measure C:
  - `A` → `(A + C)`
  - `(D / A)` → `(D / (A + C))`
  - `(D / (A + B))` → `(D / (A + B + C))`
  - `(A + B)` → `(A + B + C)`
  - `A + B` → `A + B + C` (no brackets added)
  - `(D / A)` + C, dimension E → `((D / (A + C)) / E)`
  - `(D / E)` + B, C → `((D / E) / (B + C))`
  - `A + B` + C, E → `((A + B + C) / E)`: stored text without outer brackets is
    bracketed before something is nested after it (precedence analytical, not checked
    in Tableau)
  - The last stored field has an axis when `_is_continuous` says so (sheet dependencies,
    else the `qk` suffix), or when it is `[Multiple Values]`, `[Latitude (generated)]`
    or `[Longitude (generated)]`. An axis earlier on the shelf doesn't count.

## Architectural / design changes

- **One shelf function.** `_build_shelf(fields, current="", table=None)` in
  `xml_helpers.py` takes `(ref, has_axis)` pairs instead of plain refs:
  - without `current` it builds a shelf from scratch (create, reorder, combo);
  - with `current` (modify) it changes only the end of the stored text and nests the
    rest after it, by calling itself with the changed text as one field without an axis.
- **Callers decide what has an axis**, from `ci_type` of the resolved field. The combo
  chart passes `False` for its dimensions. `xml_helpers` stays free of field lookups.
- **`_is_continuous` and `_ref_parts` move** from `palette_xml.py` down to
  `xml_helpers.py` (a lower layer), so `_build_shelf` can read the type of the last stored
  field the way the colour code does. `palette_xml`, `tools/encodings.py` and
  `tools/themes.py` import them from there. Their behaviour is unchanged. No new
  module, no `.importlinter` change.
- **Shelf text is never split** on ` / ` or ` + `: the last field is found with the
  existing `formula_text._CHAIN_RE`, so field names holding these strings are safe.
- **One `<pane>` stays**: Tableau draws `(A + B)` with the single pane create writes.
- No new check in `tableau_check_workbook`; modify doesn't repair shelves already nested
  wrongly (`tableau_reorder_shelves` rebuilds them).

## Files

Modified:

- `src/tableau_local_mcp/xml_helpers.py`: `_build_shelf`, received `_is_continuous`,
  `_ref_parts`
- `src/tableau_local_mcp/palette_xml.py`: imports the moved functions
- `src/tableau_local_mcp/tools/encodings.py`, `src/tableau_local_mcp/tools/themes.py`:
  import paths (updated by the move tool)
- `src/tableau_local_mcp/tools/worksheets_create.py`: `has_axis` per field, `rows`
  description
- `src/tableau_local_mcp/tools/worksheets_modify.py`: modify and reorder pass
  `has_axis`; modify passes `current` and `table`; shelf input descriptions; stays at
  600 lines or fewer
- `src/tableau_local_mcp/tools/worksheets_combo.py`: passes `False` for its dimensions
- `src/tableau_local_mcp/worksheet_view.py`: `_shelf` docstring names ` + `
- `docs/architecture/architecture.md`: ` + ` in the shelf notation; import list after the
  move
- `tests/test_palette_xml.py`: import path (move tool); `test_is_continuous` moves out
- `tests/test_xml_helpers.py`: receives `test_is_continuous` with its own minimal table
  fixture
- `tests/tools/test_measure_prefixes.py`: `(NET / NET)` becomes `(NET + NET)`
- `tests/description_snapshot.json`
- `tests/LLM_TEST_PLAN.md`, `tests/llm_test_setups.py`: case WS-13

Created:

- `tests/tools/test_shelf_axes.py`: tool tests of create, modify, reorder and combo
- `tests/test_xml_helpers_shelf.py`: unit tests of `_build_shelf` (kept out of
  `tests/test_xml_helpers.py`, which would pass 600 lines)

## Steps

1. Move `_is_continuous` and `_ref_parts` to `xml_helpers.py` (refactor only).
2. `_build_shelf` joins neighbouring fields with an axis; create, reorder and combo use it.
3. `tableau_modify_worksheet` joins new fields with an axis to the end of the stored shelf.
4. Describe the rule in the shelf inputs and the docs.
5. LLM test case WS-13 with its setup.
