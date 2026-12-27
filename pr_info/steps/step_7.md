# Step 7 — Sets on sheets

Row 3; decisions 6, 8, 14 (sets).

## LLM prompt

Read `pr_info/steps/summary.md` (design point 5) and this file. Implement step 7 only,
test first: write `tests/tools/test_sets_on_sheets.py`, then the code. Commit once all
checks pass.

## WHERE

- `src/tableau_local_mcp/field_lookup.py`: `_PREFIX_TO_DERIVATION`, `_resolve_field_full`,
  new `_match_set`, `_field_info`, `_add_dependencies`
- `src/tableau_local_mcp/set_xml.py`: move `_USER` and `_sets` into `field_lookup.py`
  (`move_symbol`; `field_lookup` can't import `set_xml`, which imports it)
- `src/tableau_local_mcp/tools/filters_worksheet.py`: `_member`, and the `values` field
  description
- `src/tableau_local_mcp/tools/sorts.py`: the field lookups

## WHAT

```python
def _match_set(ds: etree._Element, text: str, by: str) -> etree._Element | None:
    """Find a set by caption or by internal name without brackets, ignoring case."""
```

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
  - a set and a field both named `Region`: `Region` → the field, `[io:Region:nk]` → the set
- `tests/description_snapshot.json`: the `values` description.
- Slow or integration tests: `tests/schema_cases/`, `tests/test_tool_snapshot.py`,
  `tests/test_mcp_client.py` (`TOOL_LIST_LIMIT`).
