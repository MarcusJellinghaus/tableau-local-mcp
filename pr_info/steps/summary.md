# Summary — #194 Show the details of a field and the settings of a sheet, and fix misleading replies

Issue: #194 (epic #195). Read the issue first; its decisions are binding. This plan is the
KISS version agreed in the discussion: no new module, no new import layer, one shared
formatter for field details. One reply text changes: the title error
`Give title_text, hide_title or both.` becomes `Give title_text, hide_title or a font option.`

## Goal

1. **Repairs**
   - `tableau_add_sort`: a manual order stores `ASC` unless `direction` is given (FILT-07).
   - Removal hint "Removing the sheet also works." is dropped when the sheets that use the
     field are all worksheets of the workbook (SET-08).
   - `tableau_remove_parameter`: a parameter used only by formulas gets a hint that fits
     (a fixed value, or removing the field that uses it) (PAR-05).
   - `tableau_set_worksheet_title`: font options without `title_text` restyle the existing
     title and keep its text; no text of its own → `<Sheet Name>` (LOOK-08).
2. **Details of a field** — with `name` only, only what is set: hidden, folder,
   description, aliases, group members, compute using (`tableau_list_fields`,
   `tableau_list_calculated_fields`), and the field a manual set is based on
   (`tableau_list_sets`, command `describe`).
3. **Settings of a sheet** — in the details of one sheet in `tableau_describe_workbook` and
   in the command `describe`: manual sort order, reference line label text, axis title and
   fixed range, legend shown/hidden, compute using.

## Architectural / design changes

- **No new module, no new layer.** The new sheet readers go into `describe/sheets.py`,
  which already holds the worksheet readers shared by the tool and the command. Both
  callers (`tools/describe_workbook.py`, `describe/markdown_sheets.py`) may import
  `describe`. `.importlinter` stays unchanged.
- **`describe/sheets.py` gets `_sheet_settings(ws, ref) -> list[tuple[str, str]]`**
  (step 8; step 9 adds `root` for the legend cards in the windows): `(label, value)` pairs.
  It also gets `_compute_using(table_calc) -> list[str]` (step 5), which reads both stored
  forms (`ordering-field`, `<order field=…>` children) and is used for fields and for
  sheets. `describe/sheets.py` never imports `describe/field_parts.py` or
  `describe/markdown_sheets.py`: both import from it, so that would be an import cycle. Field names go through the callback `ref`, so the tool shows the
  short form (`_short_ref`) and the command shows captions (`_readable_ref`). The tool
  writes `label: value`, the command `- label: value`. A sheet without these settings gets
  `[]`, so its reply is as short as today.
- **`describe/field_parts.py` becomes shared by tools and command** (its first docstring
  line changes). New:
  - `_detail_lines(root, ds, key) -> list[str]` — the one formatter for the details of a
    field, used by `tableau_list_fields` and `tableau_list_calculated_fields`, so both show
    the same lines. It imports `_compute_using` from `describe/sheets.py`.
- **`describe/datasources.py`**: `_set_info` fills `SetInfo.field` for a manual set from
  the `level` of its first member, so `_set_details` (tool) and `_set_text` (command) show
  it the way they already show the field of a Top N set.
- **`worksheet_view.py`** (below `describe`) gets only two more keys in
  `_analyze_worksheet`: `order` of a manual sort, `label` of a reference line. Its detail
  formatter and the command's `_analysis_lines` show them. Long manual orders, members and
  aliases go through `reply_stop._wrap` (lines stay under 4,000 characters).
- **`field_removal.py`**: `_refusal` compares the sheets of the uses with all worksheets;
  `_hint` keeps today's condition (all uses are formulas, element is a group, bin or
  parameter) and only picks a parameter-specific text.
- **`tools/worksheets_manage.py`**: a private `_restyle_title` sets fonts on the existing
  runs; the success replies stay `Set title of …` / `Set and hid title of …`
  (`tests/reply_snapshot.json` unchanged). Changed reply text: the error for a call
  without `title_text`, `hide_title` or a font option becomes
  `Give title_text, hide_title or a font option.`
- Tool descriptions change → `tests/description_snapshot.json` is regenerated
  (`UPDATE_TOOL_SNAPSHOT=1`); the tool list must stay under `TOOL_LIST_LIMIT` in
  `tests/test_mcp_client.py`. The 1,544-character budget is shared across epic #195; if
  the added words don't fit, stop and ask the owner instead of raising the limit.

## Files to modify

| File | Steps |
|------|-------|
| `src/tableau_local_mcp/tools/sorts.py` | 1 |
| `src/tableau_local_mcp/field_removal.py` | 2, 3 |
| `src/tableau_local_mcp/tools/worksheets_manage.py` | 4 |
| `src/tableau_local_mcp/describe/field_parts.py` | 5 |
| `src/tableau_local_mcp/describe/datasources.py` (`_set_info`) | 6 |
| `src/tableau_local_mcp/tools/workbook.py` (`tableau_list_fields`) | 5 |
| `src/tableau_local_mcp/tools/calc_fields.py` | 5 |
| `src/tableau_local_mcp/tools/sets.py` | 6 |
| `src/tableau_local_mcp/describe/markdown.py` | 6 |
| `src/tableau_local_mcp/worksheet_view.py` | 7 |
| `src/tableau_local_mcp/describe/markdown_sheets.py` | 7, 8, 9 |
| `src/tableau_local_mcp/describe/sheets.py` | 5, 8, 9, 10 |
| `src/tableau_local_mcp/tools/describe_workbook.py` | 8, 9 (+ docstring 10) |
| `docs/architecture/architecture.md` | 5, 6, 7, 8 |
| `tests/description_snapshot.json` | every step that changes a tool description |
| `tests/test_field_removal_refusal.py`, `tests/removal_samples.py` | 2, 3 |
| `tests/tools/test_parameter_remove.py` | 3 |
| `tests/tools/test_titles_and_texts.py` | 4 |
| `tests/describe/test_describe_markdown.py`, `tests/describe/test_describe_markdown_sheets.py`, `tests/describe/test_describe_sheets.py` | 6–10 |

## Files to create (tests only)

- `tests/tools/test_manual_sort_direction.py` (step 1; `test_sorts.py` is at 586 lines)
- `tests/tools/test_title_fonts.py` (step 4; `test_titles_and_texts.py` is at 577 lines)
- `tests/tools/test_field_details.py` (steps 5, 6)
- `tests/tools/test_sheet_settings.py` (steps 7–10; `test_describe_workbook.py` is at 530 lines)

No source module, package or import-linter layer is created.

## Steps

1. Manual sort stores `ASC` unless a direction is given
2. No "Removing the sheet also works" when the field's sheets are all sheets
3. Parameter hint: a fixed value, or remove the field that uses it
4. Title: font options alone restyle the title
5. Details of a field in `tableau_list_fields` and `tableau_list_calculated_fields`
6. The field of a manual set in `tableau_list_sets` and the command `describe`
7. Manual sort order and reference line label text in the sheet details
8. Axis title and fixed range in the sheet details
9. Legends shown or hidden in the sheet details
10. Compute using of table calculations in the sheet details

## Notes

- File-size limit 600 lines: `worksheet_view.py` (533), `describe/datasources.py` (530,
  one small change in `_set_info`, step 6), `tools/sets.py` (523). Keep additions small.
- #191 edits the same sheet readers; whichever merges second rebases.
