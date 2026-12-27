# Step 2 — Move the palette helpers into `palette_xml.py` (no behaviour change)

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_2.md`)
for issue #191. This is a pure move: no behaviour changes, no new logic. Use the
refactoring tools (`move_symbol`) so every import is updated.

## WHERE

- New: `src/tableau_local_mcp/palette_xml.py` (module docstring: the colour field of a
  sheet and where its palette is stored)
- From `src/tableau_local_mcp/worksheet_xml.py`: `_color_field`, `_palette_encoding`
- From `src/tableau_local_mcp/tools/encodings.py`: `_workbook_palette`, `_field_caption`
- `.importlinter`: add `palette_xml` to the layer
  `workbook_io | dashboard_xml | … | worksheet_xml | …`
- `docs/architecture/architecture.md`: new `palette_xml.py` bullet; drop "colour field and
  its palette encoding" from the `worksheet_xml.py` bullet; add `palette_xml` →
  `xml_helpers` and `xml_order` to the import arrows
- New: `tests/test_palette_xml.py` (the palette tests move out of
  `tests/test_worksheet_xml.py`)

## WHAT

Same signatures as today:

```python
def _color_field(table: etree._Element) -> str | None: ...
def _palette_encoding(table: etree._Element, field: str) -> etree._Element: ...
def _workbook_palette(root: etree._Element, name: str, colors: list[str]) -> None: ...
def _field_caption(table: etree._Element, ref: str) -> str: ...
```

## HOW

- `tools/encodings.py` and `tools/themes.py` import from `tableau_local_mcp.palette_xml`.
- `palette_xml.py` imports only `xml_helpers` (`_table_style_rule`) and `xml_order`
  (`_WORKBOOK_ORDER`, `_insert_in_order`).
- Update `worksheet_xml.py`'s module docstring ("…marks and palettes" → without palettes).

## ALGORITHM

None (move only).

## DATA

Unchanged.

## TESTS

- Move `test_color_field_*` and `test_palette_encoding_*` from
  `tests/test_worksheet_xml.py` to `tests/test_palette_xml.py`, with the import changed.
- No other test changes; the full test suite and the import contracts must stay green.
- Slow/integration tests exercising this step: none beyond the full suite.
