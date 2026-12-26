# Step 1: Right references and dependency columns for fields stored only in the connection

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_1.md`) of issue #93.
> Write the tests first, then the code. Only this step: `_find_column_in_ds` and the seven #95 tools
> are step 2, the duplicate fix is step 3. One commit.

## WHERE

- `src/tableau_local_mcp/xml_helpers.py` — new `_field_column`, new `_field_candidates`, changed
  `_resolve_field_full`
- `src/tableau_local_mcp/worksheet_xml.py` — changed `_add_dependencies`, `_dependency_column` deleted
- `docs/architecture/architecture.md` — `xml_helpers.py` bullet
- Tests: `tests/test_xml_helpers.py`, `tests/test_worksheet_xml.py`, new `tests/tools/test_sample_fields.py`

`xml_helpers.py` has 540 lines; it must stay under 600 after step 2 too. Keep docstrings short.

## WHAT

```python
def _field_column(raw: etree._Element) -> etree._Element:
    """Return a new, detached <column> for a column without a role (a raw connection column)."""

def _field_candidates(ds: etree._Element) -> list[etree._Element]:
    """The datasource's columns as the field lookups search them."""
```

`_resolve_field_full(simple_name, ds_elem, ds_name)` keeps its signature and return dict.
`_add_dependencies(view, ds, infos)` keeps its signature.

## ALGORITHM

`_field_column`:
```
dt = raw.get("datatype", "string")
role, type = (measure, quantitative) if dt in (real, integer)
             else (dimension, ordinal) if dt in (date, datetime) else (dimension, nominal)
name = "[" + raw.get("name", "").replace("]", "]]") + "]"
return etree.Element("column", datatype=dt, name=name, role=role, type=type)   # no ordinal
```

`_field_candidates`:
```
cols = ds.findall("column") + _own_columns(ds)       # direct first; no <datasource-dependencies> copies
return [c for c in cols if c.get("role")] + [c for c in cols if not c.get("role")]
```
Duplicates in the list are harmless (first match wins).

`_resolve_field_full` — replace `columns = ds_elem.findall("column") + _own_columns(ds_elem)` with
`columns = _field_candidates(ds_elem)`. In the loop:
```
name = col.get("name", "")
internal = (name.strip("[]") if col.get("role") else name).replace(" (Custom SQL Query)", "")
... caption / internal match as today ...
if not col.get("role"): col = _field_column(col)     # right after the match, before role/type are read
```
The rest (role, type, `has_calc`, prefix, suffix, `qualified_name` from `col.get("name").strip("[]")`)
stays as it is; the reference text for names with `]` stays with #106. Update the comment
"Direct columns first: the connection holds raw columns without role or type." accordingly.

`_add_dependencies`:
```
col_name = info["column_elem"].get("name", "")            # unchanged, no strip / re-bracket
if col_name not in columns: deps.append(copy.deepcopy(info["column_elem"])); columns.add(col_name)
```
Delete `_dependency_column`; drop the now-unused import if any.

## DATA

`_field_column` result, e.g. for `<column datatype='real' name='Amount' ordinal='3'/>`:
`<column datatype='real' name='[Amount]' role='measure' type='quantitative'/>`, `getparent()` is None.
`_resolve_field_full` for `Amount` on the sample: `qualified_name == "[sum:Amount:qk]"`,
`internal_name == "Amount"`, `column_elem` is the new column. For `Order Date`: `[none:Order Date:ok]`.

## TESTS

`tests/test_xml_helpers.py`:
- `_field_column`: parametrized over `real`, `integer`, `date`, `datetime`, `string`, `boolean` →
  role and type from the table in the summary.
- `_field_column` on `<column datatype='real' name='Size [cm]' ordinal='3'/>`: attributes are exactly
  `datatype`, `name='[Size [cm]]]'`, `role`, `type`; the raw element is byte-identical afterwards.
- `_resolve_field_full` on a datasource whose only `Amount` is a raw `real` column in `<connection>`:
  `[sum:Amount:qk]`, `column_elem.get("role") == "measure"`, `column_elem.getparent() is None`,
  raw column unchanged.
- `_resolve_field_full`: a nested column with a role is found before a raw column of the same name
  that comes earlier in document order.
- The existing `test_resolve_field_full_prefers_direct_column` keeps passing.

`tests/test_worksheet_xml.py`:
- Keep `test_add_dependencies_writes_clean_column_for_raw_connection_column` (string → dimension /
  nominal) and add the same for a raw `real` column: one column `[Amount]`, role `measure`, type
  `quantitative`, column-instance `[sum:Amount:qk]` with type `quantitative`.

New `tests/tools/test_sample_fields.py` (shared by steps 1–3):
- Size rule: keep the file under the 600-line limit. If it gets close while doing steps 2–3, move the
  step 2 lookup-only cases and the #95 parametrized tool cases into a second test file (e.g.
  `tests/tools/test_sample_lookups.py`), and share the `sample` fixture between the two files through
  `tests/tools/conftest.py` or a shared helper module.
- Fixture factory `sample(*replacements: tuple[str, str]) -> Path`: copies
  `tests/sample_workbooks/basic/demo.twbx` to `tmp_path / "demo.twbx"` with `shutil.copyfile`, then
  calls the existing `_edit(path, ("version='18.1'", "version='26.3'"), *replacements)` from
  `tests/llm_test_setups.py`. No zip routine of its own. `_edit` raises `ValueError` when a
  replacement matches nothing, so a version swap or rename that misses fails the test instead of
  leaving the copy unchanged. If importing the private `_edit` from `llm_test_setups.py` is awkward
  (lint or import rules), move `_rewrite` and `_edit` with `move_symbol` into a shared test helper
  module (e.g. `tests/twbx_edit.py`) and import them from there in both files.
  Constants: datasource `federated.07fu49913oy1311csguh715cu05l`.
- Precondition test: the untouched copy (parsed once so it is cached) has `schema_errors(path) == []`.
  If no version replacement makes the untouched sample schema-valid, write one line to
  `pr_info/.blocked.txt` and stop.
- Create worksheet with all four fields (e.g. rows `Product`, `Order Date`; cols `Amount`; color
  `Region`): shelf references `[sum:Amount:qk]`, `[none:Order Date:ok]`, `[none:Product:nk]`,
  `[none:Region:nk]`; the new sheet's dependency `<column>` for `Amount` and for `Product` has the same
  attributes as the one in `Sheet 1`; `Order Date` gets `role='dimension' type='ordinal'`; schema valid.
- Create worksheet with `measure_filter=["Amount"]`: the written references use `[sum:Amount:qk]`.
- One case per tool, each asserting the exact reference text written and the dependency column role
  where the tool writes one (read each tool's input model for the smallest valid call):
  `tableau_create_combo_chart`, `tableau_modify_worksheet`, `tableau_reorder_shelves`,
  `tableau_add_encoding` with `aggregation='avg'` (→ `[avg:Amount:qk]`, column role `measure`),
  `tableau_add_worksheet_filter`, `tableau_add_reference_line`, `tableau_add_action` field mappings
  (e.g. `Order Date` → `[none:Order Date:ok]`), `tableau_set_tooltip` (`<Amount>` → `[sum:Amount:qk]`).
- Explicit prefix `avg:Amount:qk` on a new sheet: the dependency column has role `measure`.
- `tableau_set_axis`: first put `Amount` on a shelf of a sheet (on `Sheet 1` it is on neither shelf),
  then `field_name="Amount"` and `field_name="sum:Amount:qk"` both succeed.
- Name with `]`: `sample(("name='Amount'", "name='Size [cm]'"))` (renames only the raw columns);
  `tableau_add_encoding` with `sum:Size [cm]:qk` twice (detail, then color) on one sheet → exactly one
  dependency column `[Size [cm]]]`, schema valid.
- In every changing case: the raw columns in `<connection>` are unchanged.

Slow / integration tests: none.
