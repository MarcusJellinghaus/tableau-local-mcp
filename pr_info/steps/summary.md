# Summary — #191: formatting that has no effect in Tableau

Six tools report success but write XML that Tableau Public 2026.3.3 (format 18.1) ignores.
The issue measured the right form for each. This change writes that form, cleans up the
old entries when the same option is set again (decision 8), and reads the new forms back.

| Topic | Written today | Written after this change |
|---|---|---|
| Pie angle | `<size>` | `<wedge-size column=…>` in the pane's `<encodings>` (new encoding type `angle`) |
| Palette of a non-continuous field | `<encoding attr='color'>` in the sheet's `<style>` | the same `<encoding>` in the datasource's `<style>`, bare `field='[none:X:nk]'`, plus that column-instance in the datasource |
| Palette of a continuous field | sheet `<style>` | unchanged; the continuous test reads the field's `type` instead of `endswith(':qk]')` |
| Sheet background | `style-rule element='worksheet'` | `style-rule element='table'` |
| Dashboard background | `style-rule element='dashboard'` | `style-rule element='table'` in the dashboard's `<style>`, plus `dash-subtitle` for the sheets' title areas |
| Grid lines (`tableau_set_axis`) | `line-visibility` in `axis` | `stroke-size='0'` + `line-visibility='off'` in `gridline`, scoped per direction or unscoped |
| Note | `<annotation class='area'>` with only `<text>` | adds `<top-left>` and `<bottom-right>` corners tied to the shelf values the caller gives |

## Steps (one commit each)

1. Pie angle: encoding type `angle`, Pie `size` → angle, note on a Pie without angle
2. Move the palette helpers into the new `palette_xml.py` (no behaviour change)
3. Palettes of non-continuous fields in the datasource, with their reader
4. Sheet and dashboard backgrounds, with the sheet background reader
5. Grid lines in `tableau_set_axis`
6. Note corners: new core module `annotation_xml.py`
7. `tableau_add_annotation` places the note
8. Reader: hidden grid lines
9. `tests/LLM_TEST_PLAN.md`

The palette reader comes with step 3 and the sheet background reader with step 4, so the
describe output never loses a palette or a background between two commits. Step 8 reads
the grid lines step 5 writes.

## Design decisions taken in planning (KISS)

- **Grid lines as a set of hidden directions.** Read `{rows, cols}` from the `gridline`
  rule, change the set (`true`/`false`, with or without a field), then remove every
  gridline pair and write the set again: both → one unscoped pair, one → a scoped pair,
  none → nothing. This covers all four cases of decision 7 with no special branches.
- **Old axis entries:** an `axis` `line-visibility` with no `stroke-size` next to it (same
  `field` and `scope`) was written by the old `tableau_set_axis` and is removed when
  `hide_gridlines` is given. The theme's own `axis` pair stays.
- **Theme `_set_fmt`:** a query without `scope` matches only formats without `scope`.
- **Notes: accept two forms, refuse the rest.** A shelf is empty, or holds one
  `none:X:nk` field with datatype `string`, or one `<aggregation>:X:qk` field with a number
  datatype (aggregation from a fixed list). Everything else is refused. A small ordered
  table gives the reason (Measure Names/Values, set, group, bin, date, number or yes/no
  dimension, generated latitude/longitude, table calculation, else a general sentence).
  Combo charts need no detection of their own: they always have several fields on one
  shelf, which is refused with that reason.
- **Measure-axis corner:** `<x-coord axis-value='120.0'><node-reference><axis>[ds].[sum:Amount:qk]</axis></node-reference></x-coord>`,
  without `cell-offset`. This comes from the schema (`VisualCoordinate-Coord-CT`) and the
  issue's "axis-value with `<axis>`"; the planned look in Tableau confirms it.
- **Note positions:** `rows_position` and `cols_position`, type `list[str | float] | None`.
  For a measure axis, numbers sent as text (`"120"`) are read as numbers.
- **Palette name:** one loop over candidates: caption → caption with the date part (for
  a date part) or the datasource label → that name numbered `2`, `3`, … The first name
  that is free, or already used by this field's datasource encoding, wins. No `<map>`
  entries (measured: no effect).
- **Theme palettes:** the same datasource entry is simply written again for every
  targeted sheet sharing a field; the reply names only the sheets coloured by that field
  that the call did not target.
- **One "aggregated" test** (`xml_helpers._is_aggregated_ref`, built on the allow-list
  `xml_helpers._AGGREGATIONS`) decides both "pie `size` becomes the angle"
  (`tableau_create_worksheet`) and "angle refused for a dimension"
  (`tableau_add_encoding`); continuous dates (`tdy:…:qk`) are not aggregated.
  `annotation_xml` uses the same allow-list for measure axes.
- **The theme's first pass** already removes `background-color` from every rule of a
  targeted sheet, `worksheet` included; only `tableau_set_worksheet_format` and the
  dashboard rule need their own clean-up of old backgrounds.

## Architectural changes

- **New core module `palette_xml.py`**, in the `.importlinter` layer of `worksheet_xml`
  (same-layer modules can't import each other, so the palette helpers move into it):
  `_color_field`, `_palette_encoding` (from `worksheet_xml.py`), `_workbook_palette`
  (from `tools/encodings.py`), plus new `_is_continuous`, `_palette_name`,
  `_sheets_coloured_by` and the reader `_sheet_palettes`. Used by
  `tools/encodings.py`, `tools/themes.py` and `worksheet_view.py`.
- **`_field_caption(root, ref)` moves from `dashboard_layout_xml.py` to
  `xml_helpers.py`** (step 3) and learns set captions; `dashboard_layout_xml`,
  `tools/describe_workbook.py` and `palette_xml` import it from there. The sheet-based
  `tools/encodings._field_caption(table, ref)` is deleted.
- **`xml_helpers.py`** gains `_AGGREGATIONS` and `_is_aggregated_ref` (step 1).
- **New core module `annotation_xml.py`**, in the same layer: classifies the Rows and
  Columns shelves and builds the two note corners (`_add_corners`). Used by
  `tools/annotations.py`.
- **`worksheet_xml.py`** loses the palette helpers and gains `_pie_without_angle` and the
  grid line reader `_hidden_gridlines` (shared by `tools/formatting.py` and
  `worksheet_view.py`).
- `docs/architecture/architecture.md` gets entries for both new modules, a shorter
  `worksheet_xml` entry, the `_field_caption` move in the `xml_helpers` /
  `dashboard_layout_xml` entries, and the import arrows `palette_xml` → `xml_helpers`,
  `xml_order` and `formula_text`; `annotation_xml` → `xml_helpers`, `formula_text` and
  `value_keys`.
- No new tools. New inputs: `rows_position` and `cols_position` on
  `tableau_add_annotation`; new encoding type `angle` on both encoding tools.

## Files created or modified

Created:
- `src/tableau_local_mcp/palette_xml.py`
- `src/tableau_local_mcp/annotation_xml.py`
- `tests/test_palette_xml.py`
- `tests/test_annotation_xml.py`

Modified (source):
- `src/tableau_local_mcp/xml_helpers.py`
- `src/tableau_local_mcp/dashboard_layout_xml.py`
- `src/tableau_local_mcp/tools/describe_workbook.py` (import of `_field_caption` only)
- `src/tableau_local_mcp/worksheet_xml.py`
- `src/tableau_local_mcp/worksheet_view.py`
- `src/tableau_local_mcp/describe/markdown_sheets.py`
- `src/tableau_local_mcp/tools/encodings.py`
- `src/tableau_local_mcp/tools/worksheets_create.py`
- `src/tableau_local_mcp/tools/worksheets_modify.py`
- `src/tableau_local_mcp/tools/themes.py`
- `src/tableau_local_mcp/tools/formatting.py`
- `src/tableau_local_mcp/tools/annotations.py`
- `.importlinter`
- `docs/architecture/architecture.md`
- `README.md`

Modified (tests and snapshots):
- `tests/test_worksheet_xml.py`, `tests/test_worksheet_view.py`,
  `tests/test_xml_helpers.py`, `tests/test_dashboard_layout_xml.py`
- `tests/tools/test_encodings.py`, `tests/tools/test_worksheets_create.py`,
  `tests/tools/test_worksheets_modify.py`, `tests/tools/test_themes.py`,
  `tests/tools/test_formatting.py`, `tests/tools/test_annotations.py`,
  `tests/tools/test_describe_workbook_visuals.py`
- `tests/describe/test_describe_markdown.py`, `tests/describe_samples.py`
- `tests/schema_cases/cases_look.py`, `cases_marks.py`, `cases_annotations.py`,
  `reply_cases_format.py`, `reply_cases_marks.py`
- `tests/tool_snapshot.json`, `tests/description_snapshot.json`,
  `tests/reply_snapshot.json`
- `tests/LLM_TEST_PLAN.md`

## Snapshots and the tool list budget

- Tool and description snapshots: rerun `tests/test_tool_snapshot.py` with
  `env_vars={"UPDATE_TOOL_SNAPSHOT": "1"}`, review the diff, rerun without it.
- Reply snapshot: rerun `tests/schema_cases/test_reply_snapshot.py` with
  `env_vars={"UPDATE_REPLY_SNAPSHOT": "1"}`, review, rerun without it.
- `TOOL_LIST_LIMIT` (`tests/test_mcp_client.py`) has about 1,465 characters left, shared
  with #177 and #194. Every step that adds description text shortens existing
  descriptions of the same tools, so `tests/test_mcp_client.py` keeps passing without
  raising the limit.

## Open items for the owner

Checks in Tableau on the issue's branch, before the merge (from the issue):
- the dashboard background and the sheets' title areas (`dash-subtitle`, decision 6)
- title and header text in a dark theme without `header_font_color` (decision 5)
- notes on upright bars (text on Columns), on a text table (text on both shelves), on a
  scatter plot (two measure axes; confirms the `axis-value` corner form), and with one
  measure and an empty other shelf; if one isn't shown, the tool must refuse that sheet
  type
- a long note text on a single row: if it is cut off, the description of
  `tableau_add_annotation` should recommend a range of two values

After the merge: WS-04, LOOK-02, LOOK-05, LOOK-07, LOOK-08 and LOOK-09 in Tableau
(part 2 of `tests/LLM_TEST_PLAN.md`).
