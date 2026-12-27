# Summary — #192: field tools break sheets or have no effect in Tableau

The tools report success, but Tableau shows a broken sheet or no change for: hidden fields
in use, sets named like a field, sets and groups on sheets, folders, and the aggregation
prefix of calculated measures. The issue (#192) holds the measured XML forms and the 15
decisions; this plan follows them.

## Root causes

| Row | Cause |
|---|---|
| 1 hide a used field | `tableau_hide_field` never looks at the field's uses |
| 2 set named like a field | `tableau_add_set` compares only with other `<group>` captions |
| 3 set on a sheet | the field lookup searches `<column>` elements only; sets are `<group>` |
| 4 group on a sheet | `_field_info` writes `[none:<group>:nk]`; Tableau wants `[ds].[<group>]` |
| 5 folders invisible | the datasource's `<layout show-structure='true'>` groups the list by table |
| 6, 7 aggregation | `_field_info` gives `usr:` to every calculated measure, `sum:` to every other; sorts and encodings force their aggregation |

## Design (KISS: each concern lives in one place)

1. **New core module `field_lookup.py`.** The field lookup (`_PREFIX_TO_DERIVATION`,
   `_resolve_field_full`, `_match_column`, `_sql_free`, `_field_info`) moves out of
   `xml_helpers.py`, and the sheet dependency writers (`_DEPS_PRECEDING`,
   `_add_dependencies`, `_remove_same_field_filters`) move out of `worksheet_xml.py`.
   Both source files are close to 600 lines, and everything about "a field on a sheet"
   then lives in one module. Layer: below `field_refs`, above `xml_helpers`.
2. **One prefix rule, in `_field_info`.** `_measure_prefix(col)` gives `usr` for an
   aggregated formula, `sum` for a row-level number, `ctd` for any other row-level measure.
   `_field_info` uses it as the default. It also corrects an explicit prefix: an aggregated
   field always gets base prefix `usr`; `usr` on a row-level field becomes the field's
   default. A correction puts a reply note into the info dict (`note`) and keeps the form
   as typed (`typed_name`), so the remove tools still find references an older version
   wrote. Sorts and encodings pass their aggregation as an explicit prefix only when the
   user gave it. That gives decisions 1, 2, 12 and 13 in one place. `_ranking_expression`
   uses `_measure_prefix` too.
3. **The formula reader** `_is_aggregate(formula, aggregated_ref)` sits in
   `formula_text.py`, next to `_split_formula`. It reads text only and asks a callback about
   the fields a formula refers to.
4. **One gate for fields written into a sheet.** `_check_sheet_fields(infos)` refuses
   hidden fields and returns the correction notes. `_add_dependencies` calls it and returns
   its notes, so every tool that writes a field into a sheet goes through it. Tooltips and
   reference lines don't add dependencies, so they call it directly. Action mappings and
   datasource filters never reach it (decision 4).
5. **Sets and groups need no special code in the tools.** `_field_info` picks the form from
   the element: a set (`<group>`) → `[io:<set>:nk]`, derivation `InOut`; a group (a column
   with `calculation class='categorical-bin'`) → direct `[<group>]`, whatever prefix was
   typed. `_add_dependencies` copies only `<column>` elements, copies a group's source
   column too, and writes no column instance for a direct reference.
   `_remove_same_field_filters` treats `none:X:<suffix>` and `[X]` as the same field. The
   set filter maps `In`/`Out` to `true`/`false` in `_member`.
6. **Names** go through the existing `_check_new_field_name`; names are written with
   `_escape_name`.
7. **Workbook check:** three new rules in `checks/references.py`, with their own XML
   reading, as `checks/` requires.

Unchanged on purpose: the lookup functions (`_resolve_field_full`, `_field_matcher`) stay
neutral about hidden fields; the removal tools use them. `tableau_modify_calculated_field`
keeps the prefixes of sheets that use the field (decision 15).

## Files

Created:
- `src/tableau_local_mcp/field_lookup.py`
- `src/tableau_local_mcp/filter_xml.py` (step 7: `_member` and `_categorical_filter` move
  out of `tools/filters_worksheet.py`, which is close to 600 lines)
- tests: `tests/test_filter_xml.py`, `tests/test_formula_aggregate.py`, `tests/tools/test_measure_prefixes.py`,
  `tests/tools/test_hidden_fields.py`, `tests/tools/test_new_field_names.py`,
  `tests/tools/test_sets_on_sheets.py`, `tests/tools/test_groups_on_sheets.py`,
  `tests/checks/test_check_field_forms.py`

Modified:
- `src/tableau_local_mcp/xml_helpers.py`, `worksheet_xml.py`, `formula_text.py`,
  `set_xml.py`, `field_refs.py`
- `src/tableau_local_mcp/checks/references.py`, `checks/run.py`, `checks/report.py`
- tools: `field_properties.py`, `field_organization.py`, `sets.py`, `groups_bins.py`,
  `sorts.py`, `encodings.py`, `tooltips.py`, `annotations.py`, `actions.py`, `filters_worksheet.py`,
  `worksheets_create.py`, `worksheets_modify.py`, `worksheets_combo.py` (and every module
  whose imports the move in step 1 rewrites)
- `.importlinter`, `docs/architecture/architecture.md`, `tests/LLM_TEST_PLAN.md`,
  `tests/description_snapshot.json`, and the existing tests the issue lists

## Steps

1. Move the field lookup and dependency helpers into `field_lookup.py` (no behaviour change)
2. Formula reader `_is_aggregate` in `formula_text.py`
3. Measure prefixes: `_measure_prefix`, corrections and notes everywhere a measure is written
4. Refuse a hidden field on a sheet
5. Refuse to hide a field a sheet uses
6. Names of new sets, groups and bins
7. Sets on sheets
8. Groups on sheets
9. Folders visible in the field list
10. Workbook check rules
11. LLM test plan and architecture text
