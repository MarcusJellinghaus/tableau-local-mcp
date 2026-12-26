# Summary: field tools work on a datasource's own fields only (#87)

## Problem

When a formula uses a field of another datasource (a parameter, or a calculated field of
another datasource), Tableau stores a copy of that field inside the datasource, in
`<datasource-dependencies>`. The tools search `.//column`, which also finds these copies, and
treat them as the datasource's own fields: listings show them, add refuses their names, remove
crashes on them, and 24 tools change the copy or write a reference to it.

## Design changes

- **One new helper, `_own_columns(ds)`** in `xml_helpers.py`: every `<column>` of the datasource
  in document order, except those with a `<datasource-dependencies>` ancestor. Columns in
  `<connection>`, `<extract>`, the object graph and statistical models stay in.

  ```python
  def _own_columns(ds: etree._Element) -> list[etree._Element]:
      return [
          col for col in ds.iter("column")
          if next(col.iterancestors("datasource-dependencies"), None) is None
      ]
  ```

- **The two shared lookups** (`_find_column_in_ds`, `_resolve_field_full`) keep "direct columns
  first, then the other nested columns". Only the fallback changes, from `.//column` to
  `_own_columns(ds)`. A name that only a copy uses then gives `None`, and the 24 calling tools
  already turn `None` into an error before they change anything.
- **The tooltip lookup** (`_resolve_field_ref`, `tooltips.py`) loses its own two search passes and
  calls `_resolve_field_full` for each top-level datasource except Parameters. That gives it
  "direct first", "no copies" and the connection-only fallback, so it can't drift from the shared
  lookup again. Side effect, accepted: tooltip text that the shared lookup understands now resolves
  too: `<[Sales]>`, `<sum:Amount:qk>`, and names with " (Custom SQL Query)".
- **Calculated-field tools** (`calc_fields.py`):
  - list: direct children only (`ds.findall("column")`); groups stay listed;
  - add: refuses a name used by any column in `_own_columns(ds)`;
  - remove: one loop over direct columns, then `_own_columns(ds)`. The first match is removed only
    if it is a direct child with a calculation (`ds.remove(col)`). Any other match answers "is not
    a calculated field and cannot be removed"; no match answers "not found";
  - add and remove compare a small label, case-insensitively: the caption, or the name without
    brackets when the column has no caption (`_field_label`, local to `calc_fields.py`).
- **Other listings:** `tableau_list_fields` lists `_own_columns(ds)`.
  `tableau_get_field_dependencies` uses `_own_columns(ds)` only in its calculated-fields section;
  its name map keeps the copies.
- Tool docstrings stay unchanged, so the tool snapshot stays unchanged.
- Accepted effect, no code: `tableau_remove_worksheet_filter` and `tableau_remove_sort` no longer
  turn a caption into a name through a copy. On a blended sheet, removing by caption a filter or
  sort whose field only the other datasource owns answers "No matching … found". The internal
  name still works.

## Test workbook

The new tests share one workbook, `COPIES_TWB`, defined next to `BASE_TWB` in
`tests/schema_cases/schema_case.py` and imported with
`from schema_cases.schema_case import COPIES_TWB`. Each step puts its tests in the existing test
file of the module it covers (see "Files"). `COPIES_TWB` is `BASE_TWB` with two `str.replace`
edits. Each edit must change the text exactly once; a small helper in `schema_case.py`
(`_replace_once(text, old, new)`) raises `ValueError` when `old` occurs other than once:

1. Right after the Sales open tag
   (`<datasource caption='Sales' inline='true' name='federated.sales' version='26.3'>`), a
   connection with three raw columns:

   ```xml
   <connection class='textscan' directory='.' filename='a.csv'>
     <relation name='a.csv' table='[a#csv]' type='table'><columns>
       <column datatype='real' name='Profit Ratio' ordinal='0' />
       <column datatype='real' name='Units' ordinal='1' />
       <column datatype='string' name='Segment' ordinal='2' />
     </columns></relation>
   </connection>
   ```

2. `"    </datasource>\n  </datasources>"` (the end of Sales, the last datasource) becomes the
   following, then `</datasource>`, the Targets datasource and `</datasources>`:

   ```xml
   <column datatype='real' name='[Units]' role='measure' type='quantitative' />
   <column datatype='integer' name='[Quantity]' role='measure' type='quantitative' />
   <layout dim-ordering='alphabetic' measure-ordering='alphabetic' show-structure='true' />
   <datasource-dependencies datasource='Parameters'>
     <column caption='Threshold' datatype='integer' name='[Parameter 1]' param-domain-type='range' role='measure' type='quantitative' value='10'>
       <calculation class='tableau' formula='10' />
       <range granularity='1' max='100' min='0' />
     </column>
   </datasource-dependencies>
   <datasource-dependencies datasource='federated.targets'>
     <column caption='Goal' datatype='real' name='[Calculation_2]' role='measure' type='quantitative'>
       <calculation class='tableau' formula='SUM([Target])' />
     </column>
   </datasource-dependencies>
   ```

   The Targets datasource:

   ```xml
   <datasource caption='Targets' inline='true' name='federated.targets' version='26.3'>
     <column caption='Target' datatype='real' name='[Target]' role='measure' type='quantitative' />
     <column caption='Goal' datatype='real' name='[Calculation_2]' role='measure' type='quantitative'>
       <calculation class='tableau' formula='SUM([Target])' />
     </column>
   </datasource>
   ```

What each name tests:

| Name | Where | Used for |
|------|-------|----------|
| `Threshold` | parameter copy in Sales | copy-only name: lookups fail, tooltip plain text |
| `Goal` | calculated-field copy in Sales, owned by Targets | copy-only name: add works, remove/remove/add; tooltip resolves to Targets; dependencies |
| `Units` | own measure without caption, also in `<connection>` | tooltip `[sum:Units:qk]` |
| `Quantity` | own measure without caption, only direct | add refused (name compared without brackets) |
| `Profit Ratio` | own calculated field, also in `<connection>` | remove removes the own field |
| `Segment` | only in `<connection>` | listed by `tableau_list_fields`; remove says "not a calculated field" |

The workbook has two real datasources, so every call passes `datasource_name="Sales"` where the
tool takes one.

## Files

Tests (all existing files):

- `tests/schema_cases/schema_case.py`: `COPIES_TWB` and `_replace_once`
- `tests/schema_cases/test_schema_cases.py`: `COPIES_TWB` is schema-valid (step 1)
- `tests/tools/test_workbook.py`: `tableau_list_fields` (step 1)
- `tests/test_xml_helpers.py`: the shared lookups, through their calling tools (step 2)
- `tests/tools/test_tooltips.py`: the tooltip lookup (step 3)
- `tests/tools/test_calc_fields.py`: list, add, remove (step 4)
- `tests/tools/test_field_dependencies.py`: the calculated-fields section (step 5)

Source:

- `src/tableau_local_mcp/xml_helpers.py`: `_own_columns`; the fallback of `_find_column_in_ds`
  and `_resolve_field_full`
- `src/tableau_local_mcp/tools/workbook.py`: `tableau_list_fields`
- `src/tableau_local_mcp/tools/tooltips.py`: `_resolve_field_ref`
- `src/tableau_local_mcp/tools/calc_fields.py`: list, add, remove, `_field_label`
- `src/tableau_local_mcp/tools/field_dependencies.py`: the calculated-fields section
- `docs/architecture/architecture.md`: the `xml_helpers.py` line names `_own_columns`

## Steps

1. `_own_columns`, `tableau_list_fields`, the test workbook
2. The shared lookups `_find_column_in_ds` and `_resolve_field_full`
3. The tooltip lookup reuses `_resolve_field_full`
4. The calculated-field tools: list, add, remove
5. `tableau_get_field_dependencies`: calculated-fields section without copies
