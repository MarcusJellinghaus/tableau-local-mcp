# Step 8 — Groups on sheets

Row 4; decisions 7, 10, 14 (groups).

## LLM prompt

Read `pr_info/steps/summary.md` (design point 5) and this file. Implement step 8 only,
test first: write `tests/tools/test_groups_on_sheets.py`, then the code. Commit once all
checks pass.

## WHERE

`src/tableau_local_mcp/field_lookup.py`: `_field_info`, `_add_dependencies`,
`_remove_same_field_filters`, new `_is_group`.

## WHAT

```python
def _is_group(col: etree._Element) -> bool:
    """Tell whether a column is a group: its calculation has class 'categorical-bin'."""
```

## HOW

- `_field_info` for a group: the direct form whatever the prefixes, so `[none:<group>:nk]`
  given as input also writes `[<group>]` (decision 7). `qualified_name` is the column's
  stored name, `qualified_ref` is `[<ds>].[<group>]`, derivation `None`, type `nominal`.
  The other keys keep the dimension values, so `_check_prefix(info["prefix"])` in
  `_resolve_sheet_field` and `tableau_modify_worksheet` accepts a group:
  `prefixes=("none",)`, `prefix="none"`, `base_prefix="none"`, `suffix="nk"`,
  `explicit=bool(prefixes)` as given, `note=""`.
- A group given with prefixes (e.g. `[none:<group>:nk]`) sets `typed_name` to the form as
  typed (`[none:<group>:nk]`), as step 3 does for a corrected prefix; no reply note. So
  `_field_matcher` (which matches `qualified_name` or `typed_name` for explicit input)
  still finds old `[none:G:nk]` filters and sorts. Without prefixes `typed_name` is `""`.
- `_add_dependencies`:
  - write no `<column-instance>` when `_is_group(info["column_elem"])` (the direct
    form). Not keyed on `qualified_name` equalling the column's name: the hand-built
    `[:Measure Names]` and `[Multiple Values]` infos of `tableau_create_worksheet`
    (`tools/worksheets_create.py`) match that too and keep their instances
  - for a group, also copy the column of the grouped field (`calculation/@column`), found
    among `_field_candidates(ds)` by stored name; a raw connection column goes through
    `_field_column`. That copy doesn't pass the hidden check (step 4).
- `_remove_same_field_filters`: the compared key drops the suffix, or for a direct
  reference the closing `]`, and reads `].[none:` as `].[`. So `[ds].[none:G:nk]` and
  `[ds].[G]` are the same field, for every field. Date parts (`yr:`, `mn:`) stay apart.
- A group filter needs no change in `filters_worksheet.py`: the level is `qualified_name`
  (`[<group>]`), and `_member` quotes the label of a string column (`'"East"'`).
- `tableau_add_group` writes no `default='"Other"'` (decision 10; it doesn't today, and a
  test keeps it that way).

## ALGORITHM

```
def key(ref):
    base = ref.rsplit(":", 1)[0] if ref.count(":") >= 2 else ref[:-1]
    return base.replace("].[none:", "].[", 1)
```

## DATA

Group info: `qualified_name='[<group>]'`, `qualified_ref='[<ds>].[<group>]'`,
`prefixes=("none",)`, `prefix='none'`, `base_prefix='none'`, `suffix='nk'`,
`derivation='None'`, `ci_type='nominal'`, `note=''`, `typed_name='[none:<group>:nk]'` for a
typed form, else `''`. Group
filter: `column='[ds].[<group>]'`, `level='[<group>]'`, `member='"<label>"'`.

## TESTS

- New `tests/tools/test_groups_on_sheets.py`; each result passes the schema and the
  workbook check:
  - `tableau_create_worksheet` with a group on Rows and on colour → `[ds].[<group>]`, the
    group's `<column>` with its `<calculation>` and the grouped field's column in the
    dependencies, no column instance of the group
  - input `[none:<group>:nk]` → the direct form; `_resolve_sheet_field` and
    `tableau_modify_worksheet` accept it (no unknown-prefix refusal)
  - `tableau_remove_worksheet_filter` and `tableau_remove_sort` with the typed input
    `[none:<group>:nk]` remove an old `[ds].[none:<group>:nk]` filter and sort
  - `tableau_add_encoding`, `tableau_modify_worksheet`, `tableau_reorder_shelves` with a group
  - `tableau_add_worksheet_filter` on a group → level and member as above; a new group
    filter replaces an old `[none:<group>:nk]` filter and a direct one
  - `tableau_add_sort` natural on a group
  - a group whose grouped field is hidden can be put on a sheet
  - a bin on a sheet still gets `none:<bin>:ok`
  - `tableau_add_group` writes no `default` attribute
  - `tableau_create_worksheet` with `measure_filter` still writes the
    `[:Measure Names]` and `[Multiple Values]` column instances in its dependencies
- Slow or integration tests: `tests/schema_cases/`.
