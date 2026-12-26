# Summary: exact field usage search (#100)

## Goal

`tableau_get_field_dependencies` reports every use of a field, parameter or set, and
only uses of that exact element. `tableau_analyze_visuals` lists the measures behind
`[Multiple Values]`. An unknown name is an error. The search is a core function that
#108 reuses.

## Architectural / design changes

- **New core module `src/tableau_local_mcp/field_uses.py`** (layer: next to
  `action_describe`, i.e. `action_describe | field_uses` in `.importlinter`). It holds:
  - reference reading: `_chains` (bracketed chains in a text; `_split_formula` for
    formulas, `_CHAIN_RE` otherwise and as fallback for a broken formula; raw and
    percent-decoded text), `_resolve_chain` (a chain to `(ds name, stored name, owner)`
    through `_stored_parts`, the workbook's `column-instance` map, then
    `_qualifier_readings`);
  - one recursive **scan** of the workbook (`_scan`) that records every reference with
    where it stands. Places come from **one flat table** (`_PLACES`, tag → place and
    role); an element not in the table gives `other: <tag>`;
  - the **query** `_find_uses(root, ds, elem) -> list[_Use]`: filters the scan for one
    field, parameter or set (by datasource and stored name, never by caption; the name
    comes from the `_Field` whose `elem` is the element, so raw columns and
    metadata-records work too), adds the
    indirect uses by following the scanned references of formulas, bins, groups and
    sets (visited set, no second walk);
  - Measure Values: `_measure_values(root, ws)` and `_instance_label(...)`, shared with
    `tableau_analyze_visuals`.
  - Its split is planned up front (see "File size" below).
- **Result type** `_Use(role, kind, name, place, direct, via)`; roles `use`,
  `describes`, `organised in`.
- **Field / set with the same internal name**: every reference carries an owner flag:
  `field` (an instance other than `io`), `set` (`io:` prefix, derivation `InOut`, a set
  action's `target-group`), `both` (bare `[Name]`). A reference inside the target's own
  element is never its use; so a set's `level='[Region]'` is a use of the field, not of
  the set.
- **Tool `tableau_get_field_dependencies`** becomes a thin layer: name lookup
  (`_all_fields` from `field_uses`: `_known_fields` + direct `<group>` children; `_match`
  as given, then bracketed),
  optional `datasource_name` as a filter over the per-datasource blocks, errors, and the
  grouped reply from the issue. No length limit of its own.
- **`tableau_analyze_visuals`**: only the measure list after `[Multiple Values]` is new.
- No change to `_field_matcher`, `_resolve_field_full`, `_known_fields`, `_match`.

## File size (every step)

CI runs `mcp-coder check file-size --max-lines 600`, so a step that would push
`src/tableau_local_mcp/field_uses.py`, `tests/test_field_uses.py` or a places test file
past 600 lines splits that file in the same commit. Planned splits:

- **`field_uses.py`**: the reading helpers (`_chains`, `_all_fields`, `_field_names`,
  `_instance_columns`, `_resolve_chain`) and the place table (`_PLACES`, `_ENCODINGS`)
  move with `move_symbol` to a new module `src/tableau_local_mcp/field_reading.py`. It
  imports `formula_fields`, so its layer is a new line `field_reading` directly below
  `action_describe | field_uses` in `.importlinter`; plus a line in
  `docs/architecture/architecture.md`. Its tests move to `tests/test_field_reading.py`.
- **`tests/test_field_uses.py`**, once it nears the limit: split by topic into
  `tests/test_field_uses_reading.py` (reading helpers; `tests/test_field_reading.py`
  once the module is split), `tests/test_field_uses_scan.py` (scan, special references,
  Measure Values) and `tests/test_field_uses_indirect.py` (indirect walk).
- **Places tests**: one file per places step from the start:
  `tests/test_field_uses_places_sheet.py` (step 7),
  `tests/test_field_uses_places_datasource.py` (step 8),
  `tests/test_field_uses_places_workbook.py` (step 9). `_Place` and `_check_place` live
  once in `tests/field_uses_place_case.py` (created in step 7, no tests of its own).

## Decisions taken for this plan (not spelled out in the issue)

- Measure Values place label: `Measure Values (<aggregation>)`, derivation in lower case,
  `None` as `as is` (issue example `Measure Values (as is)`).
- Readable measure: `SUM(Amount)`; an instance of the table column
  (`datatype='table'`, the object-id column) is `row count`.
- Indirect line names the field the reached sheet uses itself: `sheet N2 (Net2)`.
- Highlight `field-captions` and URL `<Caption>` placeholders match by caption in any
  datasource (rather too often than too rarely).

## Files

Created:

- `src/tableau_local_mcp/field_uses.py`
- `tests/test_field_uses.py`
- `tests/field_uses_place_case.py`
- `tests/test_field_uses_places_sheet.py`, `tests/test_field_uses_places_datasource.py`,
  `tests/test_field_uses_places_workbook.py`
- Only in the step that crosses 600 lines: `src/tableau_local_mcp/field_reading.py`,
  `tests/test_field_reading.py`, and the topic files of `tests/test_field_uses.py`
  (see "File size")

Modified:

- `src/tableau_local_mcp/tools/field_dependencies.py`
- `src/tableau_local_mcp/tools/analysis_visuals.py`
- `tests/tools/test_field_dependencies.py`
- `tests/tools/test_action_listing.py` (parses the old reply)
- `tests/tools/test_analysis_visuals.py`
- `tests/tool_snapshot.json` (new `datasource_name`)
- `.importlinter`
- `docs/architecture/architecture.md`
- `README.md` (tool line)

## Steps

1. Reference reading helpers, new module, layer and architecture line.
2. Scan and direct uses (owners, context datasources, places, skip rules, roles).
3. Special references (set/field owner rule, captions and placeholders, custom SQL,
   `slices`, nested worksheets).
4. Measure Values in the search.
5. Indirect uses.
6. Tool rewrite: input, lookup, errors, reply.
7. One parametrised test per place: sheet places.
8. One parametrised test per place: datasource places.
9. One parametrised test per place: dashboard, story and workbook places.
10. `tableau_analyze_visuals` lists the measures behind `[Multiple Values]`.

Every step applies the "File size" splits when it crosses 600 lines.
