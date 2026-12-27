# Step 3 — Palettes of non-continuous fields go into the datasource

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_3.md`)
for issue #191 (decisions 4 and 8, final-round decisions 6–8). Write the tests first,
then the code. The palette logic lives in `palette_xml.py`; both tools only call it.

## WHERE

- `src/tableau_local_mcp/palette_xml.py`
- `src/tableau_local_mcp/xml_helpers.py` (`_field_caption`, moved from
  `dashboard_layout_xml.py`)
- `src/tableau_local_mcp/dashboard_layout_xml.py`, `src/tableau_local_mcp/tools/describe_workbook.py`
  (import `_field_caption` from `xml_helpers`)
- `src/tableau_local_mcp/tools/encodings.py` (`tableau_set_color_palette`; delete its
  `_field_caption(table, ref)`)
- `docs/architecture/architecture.md`
- `src/tableau_local_mcp/tools/themes.py` (`mark_palette`)
- `src/tableau_local_mcp/worksheet_view.py` (`_analyze_worksheet`: the block reading
  `style/style-rule[@element='mark']/encoding[@attr='color']` becomes one call of
  `_sheet_palettes`, same `color_palettes` data)

## WHAT

```python
def _is_continuous(table: etree._Element, field: str) -> bool:
    """Whether the sheet's colour field is continuous: its column-instance (else its
    <column> copy) in the sheet's <datasource-dependencies> has type='quantitative';
    without either, whether the instance ends in ':qk'."""

def _palette_encoding(
    root: etree._Element, table: etree._Element, field: str
) -> etree._Element:
    """Return a fresh <encoding attr='color'> for the field, where Tableau reads it:
    continuous → the sheet's mark rule (type 'interpolated'); otherwise the mark rule of
    the datasource the ref names, with the bare instance (type 'palette')."""

# xml_helpers.py (moved from dashboard_layout_xml.py, same signature)
def _field_caption(root: etree._Element, ref: str) -> str:
    """Name the field of a column reference, looked up in the top-level datasource the
    ref names: the column's (or group's) caption, else its name; extended here so a set
    (a <group> element, which _find_column_in_ds doesn't find) gives its caption or
    name too; ref itself when nothing is found."""

def _palette_name(root: etree._Element, field: str) -> str:
    """Name for a custom palette of the field: free or already this field's own."""

def _sheets_coloured_by(root: etree._Element, field: str) -> list[str]:
    """Names of the worksheets whose colour field is this ref, in file order."""

def _sheet_palettes(root: etree._Element, table: etree._Element) -> list[dict[str, str]]:
    """The palettes Tableau applies to the sheet: those of continuous fields from the
    sheet's mark rule, the colour field's palette from its datasource's mark rule
    (bare field compared with the datasource added). Sheet entries of non-continuous
    fields are ignored, as Tableau ignores them."""
```

The palette reader is part of this step, not step 8, so the describe output never loses
a palette between two commits.

`tools/encodings._field_caption(table, ref)` is deleted; `palette_xml` uses the shared
`xml_helpers._field_caption(root, ref)` instead: a group has no column-instance on the
sheet and a set no `<column>` copy, so the caption must come from the datasource. Move it
with `move_symbol` from `dashboard_layout_xml.py` to `xml_helpers.py` (the tool updates
the imports in `dashboard_layout_xml.py` and `tools/describe_workbook.py`), then add the
set lookup. `_find_column_in_ds` already lives in `xml_helpers`, so the move adds no
import to `xml_helpers`; `dashboard_layout_xml` and `tools/describe_workbook.py` change
their import of `_field_caption` to `xml_helpers`, and `dashboard_layout_xml` already
imports `xml_helpers`, so no new arrow there.

## HOW

- The datasource comes from the colour ref (`_ref_datasource` in `xml_helpers`), never
  from the sheet's main datasource.
- Datasource side: find or create `<style>` with `_insert_in_ds_order`, then
  `<style-rule element='mark'>`; remove any `<encoding attr='color' field=<bare>>` there,
  append the new one. Copy the sheet's `<column-instance>` of the field into the
  datasource (`_insert_in_ds_order`) when the datasource has none of that name; a group
  (`[<group>]`) has no column-instance and gets none.
- Decision 8: for a non-continuous field, also remove the sheet-level
  `<encoding attr='color' field=<ref>>` from the sheet's mark rule (Tableau ignores it).
- `tableau_set_color_palette`:
  - `palette_name` → `enc.set("palette", …)` (both kinds).
  - several `custom_colors`: continuous → nested `custom-interpolated` palette at the
    sheet as today; otherwise `_palette_name` → `_workbook_palette` → `enc.set("palette")`.
  - Order: call `_palette_name` **before** `_palette_encoding`, which removes the field's
    datasource encoding. Only then can `_palette_name` still see the field's own palette
    and reuse its name.
  - `reverse` as today.
  - replace `field.endswith(":qk]")` by `_is_continuous`.
  - reply: as today, plus, for a non-continuous field, `"Also changes: 'S2', 'S3'."` for
    the other sheets of `_sheets_coloured_by`.
- `tableau_apply_theme` with `mark_palette`: for every target
  `_palette_encoding(root, table, field).set("palette", params.mark_palette)` (writing the
  same datasource entry twice is harmless); reply note names the sheets of
  `_sheets_coloured_by` (non-continuous fields only) that are not targeted.
- Old `<sheet> <field>` palettes in `<preferences>` stay (final round 8).
- `docs/architecture/architecture.md`: the `palette_xml` import arrow becomes
  `palette_xml` → `xml_helpers` (`_table_style_rule`, `_ref_datasource`,
  `_field_caption`), `xml_order` (`_insert_in_order`, `_insert_in_ds_order`) and
  `formula_text` (only if `_split_chain` / `_unbracket` are used), matching the arrows in
  `summary.md`; the `xml_helpers` bullet names `_field_caption`, and the
  `dashboard_layout_xml` bullet no longer does.
- `_analyze_worksheet(ws, instances)` gets the root through `ws.getroottree().getroot()`
  and calls `_sheet_palettes(root, table)`; the palettes stored on pane encodings are read
  as today.
- Descriptions: `tableau_set_color_palette` and `mark_palette` say that a palette of a
  text field (anything not continuous) applies to every sheet coloured by that field.
  Shorten existing text to stay under `TOOL_LIST_LIMIT`.

## ALGORITHM

```
# _palette_name
caption = _field_caption(root, field)
second = f"{caption} ({date part})" if the prefix is a date part else f"{caption} ({ds label})"
for name in (caption, second, f"{second} 2", f"{second} 3", ...):
    if name not in preference palettes or name == current palette of the field's ds encoding:
        return name
```

## DATA

- Datasource XML, e.g.:
  `<style><style-rule element='mark'><encoding attr='color' field='[none:Product:nk]' palette='Product' type='palette' /></style-rule></style>`
  and `<column-instance column='[Product]' derivation='None' name='[none:Product:nk]' pivot='key' type='nominal' />`
  (copied from the sheet).
- Reply of `tableau_set_color_palette` with custom colours on Product:
  `"Set colors on 'Regions', new palette 'Product'. Also changes: 'Sheet 2'."`

## TESTS

- `tests/test_xml_helpers.py`: the `_field_caption` tests move here from
  `tests/test_dashboard_layout_xml.py` (import changed); add a set caption case.
- `tests/test_palette_xml.py`: `_is_continuous` parametrized (`none:…:nk` → False;
  `sum:…:qk`, `[Multiple Values]`, `[pcto:sum:Amount:qk:2]`, generated latitude → True);
  `_palette_encoding` for a text field writes into the datasource with the bare field and
  the column-instance, and removes the old sheet entry; twice leaves one encoding (this
  replaces `test_palette_encoding_twice_leaves_one_encoding`); a group gets no
  column-instance; `_palette_name` free / own / taken (date part, other datasource,
  user palette) / numbered; `_sheets_coloured_by`.
- `tests/tools/test_encodings.py`: custom colours on a text field → palette named after
  the field, encoding in the datasource; update
  `test_custom_dimension_colors_twice_leave_one_palette` so a second call with custom
  colours on the same field keeps the palette name `Product`, creates no
  `Product (<ds label>)` and leaves exactly one palette; a measure keeps its palette at
  the sheet (custom and built-in, with `reverse`); reply names other sheets.
- `tests/tools/test_themes.py`: `mark_palette` on a text field writes into the datasource;
  update `test_mark_palette_names_sheets_without_color_encoding`; reply names
  untargeted sheets with the same colour field.
- `tests/test_palette_xml.py`: `_sheet_palettes` reads a measure's palette at the sheet,
  a text field's palette from the datasource, and ignores an old sheet entry of a text
  field.
- `tests/tools/test_describe_workbook_visuals.py`: `test_reports_palette_of_set_color_palette`
  — the `custom_dimension` case now expects `palette Region` (named after the field);
  add a case for a second sheet coloured by the same field without an entry of its own.
- `tests/schema_cases/cases_look.py`, `cases_marks.py`, `reply_cases_marks.py`
  (`set_color_palette-new_palette`): xpaths and replies for the datasource form.
- Snapshots: `tests/reply_snapshot.json` (`set_color_palette-new_palette`,
  `set_color_palette-custom_dimension`), `tests/description_snapshot.json`.
- Slow/integration tests exercising this step: `tests/schema_cases/`,
  `tests/test_tool_snapshot.py`, `tests/test_mcp_client.py`.
