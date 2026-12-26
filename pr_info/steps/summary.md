# Summary: field property tools on fields stored only in the connection (#95)

## Problem

In a CSV source Tableau keeps untouched fields only as raw columns in the datasource's
`<connection>` and `<object-graph>` (no role, no type, no direct `<column>`). In
`tests/sample_workbooks/basic/demo.twbx` this holds for all four fields (`Amount`, `Product`,
`Region`, `Order Date`).

- Seven tools that write on the field's own column answer "not found" for such fields:
  `tableau_hide_field`, `tableau_set_field_description`, `tableau_set_default_aggregation`,
  `tableau_convert_field_role`, `tableau_set_geo_role` (`tools/field_properties.py`),
  `tableau_add_alias` (`tools/field_organization.py`), `tableau_format_field` (`tools/formatting.py`).
- `tableau_list_fields` lists each such field twice (once per place) with role `?`, plus the internal
  table object (`datatype='table'`): 9 rows for 4 fields.

## Goal

- The seven tools create a complete `<column>` directly in the datasource and write their property
  on it. A second property on the same field reuses that column.
- `tableau_list_fields` shows each field once, with role and type, without brackets, and leaves out
  the table object: 4 rows for the sample, before and after a property is set.

## Architectural / design changes

- **New core module `src/tableau_local_mcp/field_columns.py`** with one helper,
  `_editable_column(ds, field_name, *, ignore_case=False)`. It looks the field up with
  `_find_column_in_ds`; when the result is a new, detached column (a raw match), it inserts a
  `<column>` with the same attributes into the datasource through `_insert_in_ds_order`. It sits one
  layer above `xml_helpers` and `xml_order`, because `xml_helpers` must not import `xml_order`.
  The shared lookups (`_find_column_in_ds`, `_resolve_field_full`) still never change the datasource.
- **`_find_own_column` is removed** from `xml_helpers.py`; the seven tools call `_editable_column`.
- **`xml_helpers.py` gets two small helpers:**
  - `_unbracket(name)`: removes exactly one outer `[...]` pair and turns `]]` into `]`.
    `_find_column_in_ds` uses it instead of `strip("[]")`, so `[Size [cm]]]` is found as
    `Size [cm]` and the helper doesn't create a duplicate column on every call.
    `_resolve_field_full` is not touched (#106).
  - `_dimension_type(datatype)`: `ordinal` for `date`, `datetime`, `real`, `integer`, else
    `nominal`. Used by `_field_column` (its results don't change) and by
    `tableau_convert_field_role`, which now sets the type from the datatype instead of always
    `nominal`.
- **`tableau_list_fields`** walks `_field_candidates(ds)` (columns with a role first, then raw ones),
  maps raw columns through `_field_column`, skips `datatype='table'`, and keeps the first column per
  `_unbracket(name)` (the internal name, never the caption).
- **Import rules:** `.importlinter` puts `field_columns` in the layer of `workbook_io`,
  `dashboard_xml`, `action_xml`, `worksheet_xml`; `architecture.md` describes the module and its
  imports (`field_columns` → `xml_helpers`, `xml_order`).

Unchanged on purpose: the raw columns in `<connection>` and `<object-graph>`; name, role and type
come only from `_field_column` (#93's rule); case handling of each tool stays as it is (the five
`field_properties.py` tools need the exact case, alias and format ignore it); a failed call leaves
no column, because tools edit a deep copy and store it only on success.

## Files

Created:

- `src/tableau_local_mcp/field_columns.py`
- `tests/test_field_columns.py`

Modified:

- `src/tableau_local_mcp/xml_helpers.py`
- `src/tableau_local_mcp/tools/field_properties.py`
- `src/tableau_local_mcp/tools/field_organization.py`
- `src/tableau_local_mcp/tools/formatting.py`
- `src/tableau_local_mcp/tools/workbook.py`
- `.importlinter`
- `docs/architecture/architecture.md`
- `tests/test_xml_helpers.py`
- `tests/schema_cases/cases_datasource.py`
- `tests/tools/test_sample_field_lookups.py`
- `tests/tools/test_sample_fields.py`
- `tests/tools/test_workbook.py`

## Steps

1. [step_1.md](./step_1.md): `_dimension_type`; `tableau_convert_field_role` sets the type from the
   datatype (fields that already have their own column).
2. [step_2.md](./step_2.md): `_unbracket`, `field_columns._editable_column`, the seven tools,
   import rules and architecture text.
3. [step_3.md](./step_3.md): `tableau_list_fields` lists each field once, with role and type.
