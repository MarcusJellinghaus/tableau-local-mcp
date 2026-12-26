# Step 2: the seven field property tools create the field's own column

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_2.md`) of issue #95.
Step 1 is done: `_dimension_type` is in `xml_helpers.py` and `tableau_convert_field_role` sets the
type from the datatype. Write the tests first, then the code, and make all checks pass. This step
is one commit.

## WHERE

- `src/tableau_local_mcp/xml_helpers.py`: add `_unbracket`; change `_find_column_in_ds`; remove
  `_find_own_column`.
- `src/tableau_local_mcp/field_columns.py` (new): `_editable_column`.
- `src/tableau_local_mcp/tools/field_properties.py`: five tools.
- `src/tableau_local_mcp/tools/field_organization.py`: `tableau_add_alias`.
- `src/tableau_local_mcp/tools/formatting.py`: `tableau_format_field`.
- `.importlinter`, `docs/architecture/architecture.md`.

## WHAT

```python
# xml_helpers.py
def _unbracket(name: str) -> str: ...

# field_columns.py
def _editable_column(
    ds: etree._Element, field_name: str, *, ignore_case: bool = False
) -> etree._Element | None: ...
```

## HOW

- `field_columns.py` imports `_find_column_in_ds` from `xml_helpers` and `_insert_in_ds_order` from
  `xml_order`. Module docstring: the column a tool may write a field property on.
- The seven tools replace `_find_own_column(...)` by `_editable_column(...)` with the same arguments
  (`ignore_case=True` stays only in `tableau_add_alias` and `tableau_format_field`), and import it
  from `tableau_local_mcp.field_columns`. Drop `_find_own_column` from their `xml_helpers` imports.
- `_find_column_in_ds`: for a column with a role, `name = _unbracket(name)` instead of
  `name.strip("[]")`. Don't touch `_resolve_field_full` or `_ref_matches_field`.
- `.importlinter`: add `field_columns` to the layer
  `workbook_io | dashboard_xml | action_xml | worksheet_xml`.
- `architecture.md`:
  - `xml_helpers.py` bullet: drop `_find_own_column`; mention `_unbracket` (one bracket pair off,
    `]]` → `]`).
  - New bullet `field_columns.py`: `_editable_column`, the column the seven field property tools
    write on; for a field stored only in the connection it inserts a complete `<column>` directly in
    the datasource (`_insert_in_ds_order`). The shared lookups never change the datasource.
  - Import line: add `field_columns` → `xml_helpers`, `xml_order`.

## ALGORITHM

```python
def _unbracket(name):
    if len(name) >= 2 and name[0] == "[" and name[-1] == "]":
        return name[1:-1].replace("]]", "]")
    return name

def _editable_column(ds, field_name, *, ignore_case=False):
    col = _find_column_in_ds(ds, field_name, ignore_case=ignore_case)
    if col is None or col.getparent() is not None:
        return col                      # not found, or already part of the tree
    new = _insert_in_ds_order(ds, "column")   # after <aliases>/<column>, before <column-instance>
    new.attrib.update(col.attrib)       # datatype, name, role, type from _field_column
    return new
```

## DATA

- `_unbracket("[Size [cm]]]")` → `"Size [cm]"`; `_unbracket("[[x]]]")` → `"[x]"`;
  `_unbracket("Amount")` → `"Amount"`.
- `_editable_column` returns the column of the workbook tree to write on, or `None` when no field
  matches. For a raw field the new column has the internal name in brackets, datatype, role and
  type, no caption, e.g. `<column datatype='real' name='[Amount]' role='measure' type='quantitative'/>`.
- Tool replies stay as today; `tableau_convert_field_role` reports the derived old role
  (`measure → dimension` for `Amount`).

## TESTS

Write or change:

- `tests/test_field_columns.py` (new, mirrors `field_columns.py`). A small datasource built with
  `etree.fromstring`: a `<connection>` with raw columns `Amount` (`real`) and `Region` (`string`),
  a direct `<column caption='Region' datatype='string' name='[Region]' role='dimension'
  type='nominal'/>`, then a `<column-instance>`.
  - `test_editable_column_unknown_field_is_none`: `_editable_column(ds, "Nope")` is `None`; the
    datasource is unchanged (`etree.tostring` before and after).
  - `test_editable_column_returns_own_column_unchanged`: `_editable_column(ds, "Region")` is the
    existing direct column (`is`), with the same attributes; still one direct `column` named
    `[Region]`.
  - `test_editable_column_creates_one_column_for_raw_field`: `_editable_column(ds, "Amount")`
    returns a direct child of `ds`, the only direct `column[@name='[Amount]']`, with
    `datatype='real'`, `role='measure'`, `type='quantitative'` and no caption; it is placed right
    before the `<column-instance>` (`ds.index(new) == ds.index(instance) - 1`); the `<connection>`
    is unchanged.
- `tests/test_xml_helpers.py` (`_unbracket` and `_find_column_in_ds` live in `xml_helpers.py`)
  - Delete `test_find_own_column_raw_only_field_is_none` and
    `test_find_own_column_returns_direct_column`, and `_find_own_column` from the imports.
  - Add `test_unbracket`, parametrized: `[[x]]]` → `[x]`, `[Size [cm]]]` → `Size [cm]`,
    `[Amount]` → `Amount`, `Amount` → `Amount`.
  - Add `test_find_column_in_ds_name_with_bracket`: a datasource with a direct
    `<column datatype='real' name='[Size [cm]]]' role='measure' type='quantitative'/>` and a raw
    connection column `Size [cm]`; `_find_column_in_ds(ds, "Size [cm]")` returns the direct column.
- `tests/tools/test_sample_field_lookups.py` (sample copy via the `sample` fixture):
  - Turn `test_field_property_tools_do_not_find_raw_fields` into
    `test_field_property_tools_create_one_column`, same seven parametrized cases. Each call succeeds
    (`_run_ok`: schema valid, `<connection>` unchanged), the role-less (raw) columns of the
    datasource are unchanged (compare `etree.tostring` of every `column` without `role` in the
    datasource before and after), and the datasource has exactly one direct `column` whose name is
    `[<field>]`.
  - `test_two_properties_give_one_column`: hide `Product`, then set its description → one direct
    `column[@name='[Product]']` with `hidden='true'` and a `<desc>`; schema valid.
  - `test_name_with_bracket_gets_one_column`: `sample(("name='Amount'", "name='Size [cm]'"))`; set
    the default aggregation of `Size [cm]`, then format it → exactly one direct column named
    `[Size [cm]]]`, with both attributes; schema valid. Assert the count: the schema accepts
    duplicates.
  - `test_failed_call_leaves_no_column`: `tableau_set_default_aggregation` on `Amount` with
    aggregation `bogus` → reply starts with `Error`; the cached workbook is absent or equal to the
    file's tree (as the old test checked).
  - `test_convert_to_dimension_is_ordinal`, parametrized over `Order Date` and `Amount`:
    the direct column gets `role='dimension'`, `type='ordinal'`.
- `tests/tools/test_sample_fields.py`:
  - `test_role_change_shows_in_references`: convert `Amount` to a dimension, then
    - create worksheet `Dim` with `rows=["Amount"]` → shelf `[DS].[none:Amount:ok]`;
    - `tableau_modify_worksheet` on `Sheet 1` with `add_cols=["Amount"]` → cols
      `[DS].[none:Amount:ok]`;
    - `tableau_set_tooltip` on `Sheet 1` with `<Amount>` → run text `<[DS].[none:Amount:ok]>`.
    Assert only the references: existing sheets keep their old dependency copy (known limit).

Slow or integration tests exercising this step: none.
