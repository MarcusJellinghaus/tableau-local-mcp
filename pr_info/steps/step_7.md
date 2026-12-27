# Step 7 — Sets on sheets

Row 3; decisions 6, 8, 14 (sets).

## LLM prompt

Read `pr_info/steps/summary.md` (design point 5) and this file. Implement step 7 only,
test first: write `tests/tools/test_sets_on_sheets.py`, then the code. Commit once all
checks pass.

## WHERE

- `src/tableau_local_mcp/field_lookup.py`: `_PREFIX_TO_DERIVATION`, `_resolve_field_full`,
  new `_match_set`, `_field_info`, `_add_dependencies`
- `src/tableau_local_mcp/set_xml.py`: move `_USER`, `_sets` and `_find_set` into
  `field_lookup.py` (`move_symbol`; `field_lookup` can't import `set_xml`, which imports
  it). `_find_set` is then built on `_match_set`, so the set match exists only once.
- New `src/tableau_local_mcp/filter_xml.py` (no package imports; layer
  `app | state | xml_helpers | ...` in `.importlinter`; entry in
  `docs/architecture/architecture.md`): `_USER_NS`, `_member` and `_categorical_filter`
  move there from `tools/filters_worksheet.py` with `move_symbol`.
  `_categorical_filter` takes `values: list[str] | None` instead of the tool's `params`, so
  it no longer needs `AddWorksheetFilterInput`. That moves about 100 lines out of
  `filters_worksheet.py` (582 lines before step 3), so the step 3 notes and this step's
  In/Out handling and `values` text keep it well under 600. The In/Out handling goes into
  `_member` in `filter_xml.py`.
- `src/tableau_local_mcp/tools/filters_worksheet.py`: the call of `_categorical_filter`,
  and the `values` field description
- `src/tableau_local_mcp/tools/sorts.py`: the field lookups
- `src/tableau_local_mcp/tools/annotations.py`, `tools/actions.py`: refuse a set (see
  "Other callers")

## WHAT

```python
def _match_set(ds: etree._Element, text: str, by: str) -> etree._Element | None:
    """Find a set by caption or by internal name without brackets, ignoring case."""

def _find_set(ds: etree._Element, name: str) -> etree._Element | None:
    """Find a set by caption, else by internal name without brackets, ignoring case."""
    found = _match_set(ds, name, "caption")
    return found if found is not None else _match_set(ds, name, "internal")
```

(`is not None`, not `or`: an lxml element without children is falsy.)

`_find_set` keeps its name and callers (`set_xml`, `tools/sets.py`; `move_symbol`
rewrites their imports). Its old single loop over caption and internal name goes; caption
now wins over another set's internal name, as in the column lookup.

## HOW

- `_PREFIX_TO_DERIVATION["io"] = "InOut"`, so `_check_prefix` accepts it.
- `_resolve_field_full`: the column passes run first, unchanged, so a plain name means the
  field when a set has the same name (decision 8). Then the same caption/internal passes
  through `_match_set`. In the `prefix:name:suffix` readings, base prefix `io` matches
  sets only and every other prefix matches columns only.
- `_field_info` for a `<group>`: prefixes `("io",)`, suffix `nk`, derivation `InOut`,
  type `nominal`; `column_elem` is the group.
- `_add_dependencies`: copy `column_elem` only when its tag is `column`. A set gets only
  its column instance (`column='[<set>]'`, `name='[io:<set>:nk]'`), the form the SET-07
  setup uses and Tableau opens.
- `_member(value, column)`: for a `<group>`, `In` → `true` and `Out` → `false`, ignoring
  case. Any other value raises `"A set filter takes 'In' or 'Out'. To change the members, use tableau_modify_set."`
- `tableau_add_sort`: the field and the sort-by field are looked up with
  `_resolve_field_full` only; `_find_column_in_ds` and the `_field_info` fallback go. The
  not-found messages stay. The sort-by field's prefix comes as in step 3.
- Shelves, colour, `tableau_reorder_shelves` (`_resolve_any_field`) and
  `tableau_modify_worksheet` need no change.
- `values` description: add "for a set: 'In' or 'Out'".

### Other callers of `_resolve_field_full`

They now get a set back too: an info dict whose `column_elem` is a `<group>` without
`role` or `datatype`. What each does with it:

- Tooltips (`tools/tooltips.py`, `_resolve_field_ref`): supported. A set in a tooltip is
  written `<[ds].[io:<set>:nk]>`, the form the shelves use. Tooltips add no dependencies
  for any field (unchanged); the hidden check and notes come from `_check_sheet_fields`
  as for every field.
- Reference lines (`tools/annotations.py`, via `_resolve_sheet_field`): refused, since a
  set has no axis: `"'<set>' is a set and has no axis. A reference line needs a measure on Rows or Columns."`
  Checked right after the lookup, before anything is built.
- Action mappings (`tools/actions.py`, `_mapping_pairs` via `_resolve_sheet_field`):
  refused, since a set in an action mapping hasn't been looked at in Tableau:
  `"'<set>' is a set; an action maps fields. Map the field the set is built on."`
- Formatting (`tools/formatting.py`, via `_resolve_any_field`): refused by the existing
  check `role != "measure"` ("… is not a measure, so it has no axis."); no change.
- `_field_matcher` (remove tools): supported. A plain set name matches a stored
  `[io:<set>:nk]` through its qualifier reading; a typed `[io:<set>:nk]` matches exactly.
  When a field and a set share a name, readings with base prefix `io` match only when the
  input resolved to the set, so a plain `Region` removes the field's filter, not the
  set's (decision 8).
- `_member_datatype` (`set_xml.py`): no change. Its levels name columns, and the column
  passes run first; a level that only a set matches would read `datatype` `"string"`,
  the existing default.
- `_split_field_input` (`field_refs.py`): supported. A set name or `[io:<set>:nk]` is
  taken as a field of `ds`, not read as a datasource chain.

## ALGORITHM

```
for by in ("caption", "internal"): for spelling: column match → _field_info(col)
for by in ("caption", "internal"): for spelling: set match → _field_info(group)
for reading in _qualifier_readings(text):
    match = _match_set if reading.prefixes[-1] == "io" else _match_column
    for by in ("internal", "caption"): found → _field_info(found, ds_name, reading...)
```

## DATA

Set info: `qualified_name='[io:<set>:nk]'`, `qualified_ref='[<ds>].[io:<set>:nk]'`,
`derivation='InOut'`, `ci_type='nominal'`. Set filter:
`<filter class='categorical' column='[ds].[io:<set>:nk]'><groupfilter function='member' level='[io:<set>:nk]' member='true' .../></filter>`.

## TESTS

- New `tests/tools/test_sets_on_sheets.py`; each result passes the schema and the
  workbook check:
  - `tableau_create_worksheet` with a set on Rows and on colour → `[ds].[io:<set>:nk]`,
    one `InOut` instance, no `<column>` copy of the set
  - `tableau_add_encoding`, `tableau_modify_worksheet`, `tableau_reorder_shelves` with a set
  - `tableau_add_worksheet_filter` with `In` → `member='true'`, with `Out` → `'false'`;
    another value → refused
  - `tableau_add_sort` natural on a set
  - a set and a field both named `Region`: `Region` → the field, `[io:Region:nk]` → the set;
    `tableau_remove_worksheet_filter` with `Region` removes only the field's filter
  - `tableau_set_tooltip` (the tooltip tool) with a set in a segment → the text holds
    `<[ds].[io:<set>:nk]>`
  - `tableau_add_reference_line` (the reference line tool) with a set as `axis_field` →
    refused with the message above; the workbook stays unchanged
  - `tableau_add_action` mapping a set → refused with the message above
  - `tableau_remove_worksheet_filter` with the plain set name removes a set filter
- `tests/test_filter_xml.py` (new, for the moved module): `_member` maps `In`/`Out` (any
  case) to `true`/`false` for a `<group>`, refuses other values, and quotes a string
  member as before. The existing tool tests of `_categorical_filter` pass unchanged.
- `tests/description_snapshot.json`: the `values` description.
- Slow or integration tests: `tests/schema_cases/`, `tests/test_tool_snapshot.py`,
  `tests/test_mcp_client.py` (`TOOL_LIST_LIMIT`).
