# Summary — #48: Field, filter and sort tools change the wrong thing or ignore input

## Goal

Field, filter and sort tools must do what they report, or return an `Error …` text. Today several of them
change the wrong datasource or column, ignore inputs, write XML that Tableau's schema rejects, or report
something untrue. Full bug list and expected behaviour: GitHub issue #48.

## Architectural / design changes

All shared logic stays in `src/tableau_local_mcp/xml_helpers.py`; tool modules keep importing only core
modules (no tool-to-tool imports). No new modules, no new dependencies, no tool schema changes
(`tests/tool_snapshot.json` stays unchanged; only parameter descriptions change, which the snapshot strips).

Changes to the shared helpers (step 1):

| Helper | Change |
|---|---|
| `_find_datasource` | searches `./datasources/datasource` only, so worksheet datasource references no longer count |
| `_find_ws_datasource` | candidates in workbook order (list, not set); `max()` by column count keeps the first on a tie; shelf text matched as `[name]` with brackets |
| `_resolve_field_full` | searches direct `column` children before nested ones |
| `_find_column_in_ds` | one loop over direct then nested columns; new keyword `ignore_case: bool = False` |
| `_ref_matches_field(ds, column_ref, field_name)` | **new** — the one field matcher for the three remove tools |
| `_insert_after_last(parent, elem, preceding)` | **new** — inserts `elem` after the last child whose tag is in `preceding` |
| `_SORT_TAGS`, `_VIEW_PRECEDING` | **new** constants: all sort element tags; the tags that precede a new filter/sort in `<view>` |

Design decisions (KISS):

- **One matcher**: `_ref_matches_field` resolves the field name for each candidate filter or sort,
  against the datasource the tool already has
  (`_find_datasource` for datasource filters, `_find_ws_datasource` for worksheet filters and sorts).
  On a sheet with two datasources, a caption of the secondary one is not resolved; its internal name
  still matches.
- **One replace rule** for new worksheet filters: an existing filter with the same datasource and the
  same `prefix:name`, any suffix, is replaced. This covers "a `none:` filter is replaced whatever its
  suffix" and keeps date-part filters (`yr:` …). Local to `filters_worksheet.py`.
- **Build detached, insert last**: new filters and sorts are built with `etree.Element`, then old ones are
  removed and the new one inserted via `_insert_after_last` only once all validation has passed.
- **One position helper** serves `<view>` (filters, sorts) and `<column>` (aliases go after
  `server-captions`, `calculation`, `utility-members`, hence before `<desc>`).
- **`tableau_list_filters` shows the stored relative-date values** (period, first/last period,
  include-future) instead of translating them back, so "last 1" vs "current" needs no special case.
- **Relative date input** is checked in the tool (no `Literal`/`ge`), via an alias dict
  (`lastn`→`last`, `nextn`→`next`) and a short if/elif for the offsets.
- **Table calculation addressing** (not specified by the issue for several fields): one field →
  `<table-calc ordering-type="Field" ordering-field="[ds].[Field]"/>`; several fields → the same element
  with one `<order field="[ds].[Field]"/>` child per field (schema-valid; Tableau reading it that way is
  Tableau knowledge, not verified).

`docs/architecture/architecture.md`: the `xml_helpers.py` line and the rules gain the view insertion
rule (step 1).

Relation to #46 (deep-copy parse function, may merge first): keep each touched tool's existing way of
getting the tree (`_parse_workbook` or #46's copy function) — this issue changes neither.

## Files to modify

| File | Step |
|---|---|
| `src/tableau_local_mcp/xml_helpers.py` | 1 |
| `docs/architecture/architecture.md` | 1 |
| `src/tableau_local_mcp/tools/field_properties.py` | 2 |
| `src/tableau_local_mcp/tools/field_organization.py` | 3 |
| `README.md` | 3 |
| `src/tableau_local_mcp/tools/calc_fields.py` | 4 |
| `src/tableau_local_mcp/tools/formatting.py` | 5 |
| `src/tableau_local_mcp/tools/workbook.py` | 6 |
| `src/tableau_local_mcp/tools/filters_datasource.py` | 7 |
| `src/tableau_local_mcp/tools/filters_worksheet.py` | 8 |
| `src/tableau_local_mcp/tools/filters.py` | 9 |
| `src/tableau_local_mcp/tools/sorts.py` | 10 |
| `src/tableau_local_mcp/tools/analysis_visuals.py` | 11 |
| `src/tableau_local_mcp/tools/field_dependencies.py` | 12 |
| `tests/test_schemas.py` (schema checks of written XML) | 3, 4, 7, 8, 10 |
| `tests/conftest.py` (fixtures `write_twb`, `run_tool`) | 2 |

## Files to create

One test file per module, at the matching path (`src/tableau_local_mcp/tools/<m>.py` →
`tests/tools/test_<m>.py`):

| File | Step |
|---|---|
| `tests/test_xml_helpers.py` | 1 |
| `tests/tools/test_field_properties.py` | 2 |
| `tests/tools/test_field_organization.py` | 3 |
| `tests/tools/test_calc_fields.py` | 4 |
| `tests/tools/test_formatting.py` | 5 |
| `tests/tools/test_workbook.py` | 6 |
| `tests/tools/test_filters_datasource.py` | 7 |
| `tests/tools/test_filters_worksheet.py` | 8 |
| `tests/tools/test_filters.py` | 9 |
| `tests/tools/test_sorts.py` | 10 |
| `tests/tools/test_analysis_visuals.py` | 11 |
| `tests/tools/test_field_dependencies.py` | 12 |

Test files build their workbooks inline (workbooks are gitignored). Two shared fixtures in
`tests/conftest.py` (added in step 2, the first step that needs them) serve every test file and
`tests/test_schemas.py`; no test file redefines them:

- `write_twb` → callable `(xml: str) -> Path`: writes `xml` to `tmp_path / "wb.twb"` and returns the path.
- `run_tool` → callable `(tool, model, **fields) -> str`: `asyncio.run(tool(model.model_validate(fields)))`.

## Test rules (from the issue)

- One test per bug that fails before the fix.
- Written XML is validated with the `schema_errors` fixture on a 26.x workbook as in `tests/test_schemas.py`,
  plus checks of the values the schema cannot see: field, datasource, number of filters, offsets.
- The `_find_ws_datasource` tie asserts workbook order.

## Commits

One step = one commit: shared helpers first (step 1), then one per module (steps 2–12; `README.md` goes
with the table-calculation fix in step 3).

## Out of scope

`<format>` inside a column in `tableau_format_field`; `tableau_modify_worksheet` datasource choice;
`tableau_remove_calculated_field` with nested columns (#13).
