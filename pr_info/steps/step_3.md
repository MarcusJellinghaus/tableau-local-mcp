# Step 3 — `field_organization.py`: aliases, folders, table calculations (+ README)

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_3.md`). Implement step 3 only:
> write the tests in `tests/tools/test_field_organization.py` (new) and `tests/test_schemas.py` first, see them fail, then
> change `src/tableau_local_mcp/tools/field_organization.py` and `README.md`. All checks must pass;
> finish with one commit.

## WHERE

- `src/tableau_local_mcp/tools/field_organization.py`
- `README.md` (line "`tableau_add_table_calculation`: Add a table calculation to a worksheet.")
- `tests/tools/test_field_organization.py` (new; uses the `write_twb` and `run_tool` fixtures),
  `tests/test_schemas.py`

## WHAT

Tools changed (signatures unchanged): `tableau_add_alias`, `tableau_organize_folders`,
`tableau_add_table_calculation`. Module constant:

```python
_ALIASES_PRECEDING = ("server-captions", "calculation", "utility-members")
```

## HOW

Imports: add `_find_column_in_ds`, `_insert_after_last` from `xml_helpers`.

`tableau_add_alias`:
- `target_col = _find_column_in_ds(ds, params.field_name, ignore_case=True)`; `None` →
  `return f"Error: Field '{params.field_name}' not found in datasource '{ds_caption}'."` (no new column).
- Remove the old `<aliases>`; build `etree.Element("aliases")` **without** `enabled`, add the `<alias>`
  children, insert with `_insert_after_last(target_col, aliases_elem, _ALIASES_PRECEDING)`.

`tableau_organize_folders`:
- Resolve every name first: `cols = [_find_column_in_ds(ds, f, ignore_case=True) for f in params.field_names]`;
  any `None` → `Error: Field(s) not found in datasource '…': X, Y` before anything is created.
- `folder-item name` = the column's `name` attribute (already bracketed).
- Remove the `- **Role:** …` line from the reply. `role` parameter and its validator stay; its
  description becomes `"No effect: folders hold dimensions and measures."`.

`tableau_add_table_calculation`:
- Replace the datasource loop with `target_ds, ds_caption = _find_datasource(tree, params.datasource_name)`.
- Create the column with `_insert_in_ds_order(target_ds, "column")` instead of `etree.SubElement`.
- Addressing: resolve each field with `_find_column_in_ds(target_ds, f, ignore_case=True)`; unknown →
  `Error: Field(s) not found …` before the column is inserted. Write one
  `<table-calc ordering-type="Field">` child of `<calculation>`: one field → attribute
  `ordering-field="[ds_name].[Name]"`; several → one `<order field="[ds_name].[Name]"/>` child each.
  `ds_name` = the datasource's `name` attribute; `Name` = the column name without brackets.

`README.md`: "Add a table calculation field to a datasource."

## ALGORITHM

```
ds, cap = _find_datasource(tree, params.datasource_name)
if duplicate caption among direct columns: error
addr_cols = resolve each addressing field; if any None: error
col = _insert_in_ds_order(ds, "column"); set attrs; calc = SubElement(col, "calculation")
if addr_cols: tc = SubElement(calc, "table-calc", ordering-type="Field"); one → ordering-field, many → <order field=…/>
```

## DATA

Replies as today, minus the role line in `tableau_organize_folders`; new `Error: …` texts above.

## TESTS

`tests/tools/test_field_organization.py`:
- `tableau_add_alias`, unknown field → `Error: Field 'X' not found …`, datasource gets no new column.
- `tableau_add_alias` on a datasource whose `<connection>` holds a raw `<column name='Region'/>` →
  aliases land on the top-level `[Region]` column (fails today: raw column).
- `tableau_add_alias` on a column with `<desc>` → `<aliases>` before `<desc>`, no `enabled` attribute.
- `tableau_organize_folders` with a caption (`Amount` for `[Amount_1]`) → `folder-item name="[Amount_1]"`;
  unknown field → error, no `folders-common` created; reply has no "Role" line.
- `tableau_add_table_calculation`, two datasources and no name → error listing both.
- `tableau_add_table_calculation` with `datasource_name` on a workbook whose worksheet references that
  datasource → column lands in the top-level datasource, not in the worksheet (fails today).
- `tableau_add_table_calculation` on a datasource with `<layout>` after its columns → new column before
  `<layout>`.
- `addressing="Region"` → `table-calc[@ordering-field="[federated.sales].[Region]"]`;
  `addressing="Region,Amount"` → two `<order>` children; no `<table-calc-field>`.

`tests/test_schemas.py`:
- Use the shared `run_tool` fixture from `tests/conftest.py` (no local helper).
- On `workbook_with_sheet`: `tableau_add_alias` (Region) and `tableau_add_table_calculation`
  with `addressing="Region"` (single `ordering-field`) and with `addressing="Region,Amount"`
  (`<table-calc>` with `<order field=…/>` children) → `schema_errors(path) == []`.

Slow / integration tests: none.
