# Step 1: Move `_is_continuous` and `_ref_parts` to `xml_helpers.py`

Refactor only, no change in behaviour. Prepares step 3, where `_build_shelf` in
`xml_helpers.py` needs `_is_continuous`; `xml_helpers` can't import `palette_xml` (it sits
in a lower layer, see `.importlinter`).

## WHERE

- From `src/tableau_local_mcp/palette_xml.py` to `src/tableau_local_mcp/xml_helpers.py`
- Imports updated in `palette_xml.py`, `tools/encodings.py`, `tools/themes.py`,
  `tests/test_palette_xml.py`
- `test_is_continuous` moves from `tests/test_palette_xml.py` to `tests/test_xml_helpers.py`
- `docs/architecture/architecture.md`: the import list (`palette_xml` → `xml_helpers`
  names the moved functions; `encodings`/`themes` if listed)

## WHAT

Unchanged signatures:

```python
def _ref_parts(field: str) -> tuple[str, str]: ...
def _is_continuous(table: etree._Element, field: str) -> bool: ...
```

## HOW

- Use `mcp__mcp-tools-py__move_symbol` with `symbol_names=["_ref_parts", "_is_continuous"]`,
  `source_file="src/tableau_local_mcp/palette_xml.py"`,
  `dest_file="src/tableau_local_mcp/xml_helpers.py"`. It rewrites the imports.
- `xml_helpers.py` imports `_split_chain` and `_unbracket` from `formula_text` (allowed:
  `formula_text` is the lowest layer). Check that the module docstring of `palette_xml`
  still fits.
- Keep the docstring of `_is_continuous` general: it is no longer only about the colour
  field ("Whether a field on the sheet is continuous").

## ALGORITHM

None (move only).

## DATA

Unchanged.

## TESTS

- Move `test_is_continuous` (and any test of `_ref_parts`) from
  `tests/test_palette_xml.py` to the existing `tests/test_xml_helpers.py`, unchanged
  apart from the import path; tests follow the module they call. Remove imports left
  unused in `tests/test_palette_xml.py`.
- The colour/theme tests pass unchanged apart from the import path; the test count stays
  the same.
- Slow or integration tests: none.

## LLM prompt

Read `pr_info/steps/summary.md` and `pr_info/steps/step_1.md`. Implement step 1 only:
move `_ref_parts` and `_is_continuous` from `palette_xml.py` to `xml_helpers.py` with the
move tool, without changing behaviour, move `test_is_continuous` to
`tests/test_xml_helpers.py`, and update `docs/architecture/architecture.md`.
Run the project's checks and make one commit.
