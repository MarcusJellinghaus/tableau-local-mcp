# Step 1 — Move the field lookup and dependency helpers into `field_lookup.py`

## LLM prompt

Read `pr_info/steps/summary.md` (design point 1) and this file. Implement step 1 only: a
pure move, with no behaviour change. Use the refactoring tools (`move_symbol`) so imports
are updated project-wide. Commit once all checks pass.

## WHERE

- New: `src/tableau_local_mcp/field_lookup.py`
- From `src/tableau_local_mcp/xml_helpers.py`: `_PREFIX_TO_DERIVATION`,
  `_resolve_field_full`, `_match_column`, `_sql_free`, `_field_info`
- From `src/tableau_local_mcp/worksheet_xml.py`: `_DEPS_PRECEDING`, `_add_dependencies`,
  `_remove_same_field_filters`
- `.importlinter`, `docs/architecture/architecture.md`

## WHAT

No signature changes. The module docstring: "Look up a field given as tool input and write
what a sheet needs to use it: references, column instances, dependencies."

## HOW

- `move_symbol` with all eight names into `field_lookup.py`; it rewrites the imports in
  `src/` and `tests/`.
- `field_lookup.py` imports from `xml_helpers` (`_field_candidates`, `_field_column`),
  `xml_order` (`_insert_after_last`) and `formula_text`; nothing from higher layers.
- `.importlinter` layers: add a line `field_lookup` between `field_refs` and
  `app | state | xml_helpers | ...`.
- `architecture.md`: move the descriptions of the lookups from the `xml_helpers.py` entry
  and of the dependencies and same-field filters from the `worksheet_xml.py` entry into a
  new `field_lookup.py` entry; update the "Imports run one way" sentence
  (`field_lookup` → `xml_helpers`, `xml_order`, `formula_text`; `field_refs`, `set_xml`,
  `worksheet_xml` → `field_lookup`).

## ALGORITHM

None (move only).

## DATA

Unchanged.

## TESTS

- No new tests. The existing tests of the moved functions (`tests/test_field_lookup.py`,
  `tests/test_xml_helpers.py`, `tests/test_worksheet_xml.py`, `tests/test_field_refs.py`)
  pass with their imports rewritten.
- Slow or integration tests: the full suite, including `tests/schema_cases/`.
