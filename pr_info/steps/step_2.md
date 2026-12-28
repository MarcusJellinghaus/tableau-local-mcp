# Step 2: inner names in the workbook and the extract, and the caption column

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_2.md`) of
issue #230: use `_inner_name` for the extract column, both relation copies and both
metadata records. Add a caption column for headers that differ from their inner name.
Update the architecture doc. Tests first, then the code. One commit.

Precondition: `_inner_name` exists in `src/tableau_local_mcp/csv_workbook.py` (step 1).
If it doesn't, write one line to `pr_info/.blocked.txt` and stop.

## WHERE

- `src/tableau_local_mcp/csv_workbook.py` – `_build_workbook`
- `src/tableau_local_mcp/tools/workbook_create.py` – `tableau_create_workbook`
- `tests/tools/test_workbook_create.py`
- `tests/test_csv_workbook.py`
- `docs/architecture/architecture.md`

## WHAT

Signatures stay the same. `_build_workbook(caption, package_name, header, types,
separator, counts, created)` keeps taking the headers as written and works out the inner
names itself. `_column_record` gets the inner name as `name`, so its body stays unchanged.

## HOW

- `csv_workbook.py`: `from tableau_local_mcp.xml_helpers import _field_column`.
- `_build_workbook`, in the loop over the columns (`table` is the template's
  `datatype='table'` column, already found as `_one(ds, "column")`):

## ALGORITHM

```
for ordinal, (shown, datatype) in enumerate(zip(header, types, strict=True)):
    name = _inner_name(shown)
    raw = SubElement(columns, "column", {datatype, name, ordinal})
    _column_record(records, name, datatype, ordinal, package_name, object_id)
    if name != shown:
        field = _field_column(raw); field.set("caption", shown); table.addprevious(field)
```

The object-graph relation copy and the extract records are made after this loop, as
today, so they get the inner names too.

- `workbook_create.py`: `_extract_bytes(params.filepath, [_inner_name(h) for h in header],
  types, typed)`. Import `_inner_name` from `csv_workbook`. Everything else, including
  `_column_types` and the "Kept as text" note, keeps the headers as written.
- Docstring of `_build_workbook`: `header` is the column names as in the CSV file. Say
  that the workbook uses their inner names, plus a caption column where a name differs.
- `docs/architecture/architecture.md`:
  - The `csv_workbook.py` entry: headers become Tableau's inner names (`_inner_name`), and
    a header that differs gets a datasource column with the header as caption.
  - The import line `csv_workbook` → `twb_writer` and `formula_text` becomes
    `csv_workbook` → `twb_writer`, `formula_text` and `xml_helpers`.

## DATA

For a CSV `Size [cm],Region`, the datasource gets, before the table column:

```xml
<column caption='Size [cm]' datatype='real' name='[Size (cm)]' role='measure' type='quantitative' />
```

`Region` gets no such column. The packed CSV bytes are unchanged.

## TESTS

`tests/tools/test_workbook_create.py` (through `tableau_create_workbook`, real Hyper):

- New, parametrized `test_inner_names_in_every_place`, with header → inner name:
  - `Size [cm]` → `Size (cm)`
  - `"line\nbreak"` → `line_break`
  - `"cr\r\nlf"` → `cr__lf`
  - `"a\tb"` → `a_b`

  CSV: `"<header>",Region\n1,North\n`. After creating the workbook, assert:
  - the extract column, via `tableau_describe_hyper_table`: line 2 is
    `<inner>: DOUBLE, nullable`
  - the first `<column>` under both `<relation>` elements that hold `<columns>`
    (connection and object graph) has `name == <inner>`
  - in both `metadata-record[@class='column']` records of that column (CSV and extract):
    `remote-name == <inner>`, `remote-alias == <inner>`, `local-name == "[<inner>]"`
  - the datasource's direct `<column>` with `caption == <header>` has exactly the
    attributes `caption`, `datatype='real'`, `name='[<inner>]'`, `role='measure'`,
    `type='quantitative'`
  - no direct caption column for `Region`, i.e. exactly one direct `<column>` with no
    `datatype='table'`
  - the packed `Data/<name>.csv` equals the input bytes
  - `check_file(path) == []`
- New `test_sheet_refers_to_the_inner_name`: create a workbook from `Size [cm],Region`.
  Run `tableau_create_worksheet` with `rows=["Size [cm]"]`, `cols=["Region"]`, then
  `tableau_save_workbook` as in `test_end_to_end`. The saved worksheet's `<rows>` text
  holds `[sum:Size (cm):qk]` and not `Size [cm]`.
- Change `test_extract_round_trip`: the extract column is now `Size (cm)`, so the expected
  lines are `"Size (cm): DOUBLE, nullable"` and
  `"Order Date | Size (cm) | Größe € | Note"`.

`tests/test_csv_workbook.py`:

- `_write_package` passes `[_inner_name(h) for h in header]` to `_extract_bytes`. Import
  `_inner_name`.
- Change `test_special_names_come_back_unchanged`: `Size [cm]` now has a caption column,
  so it is listed first: `_datasource_fields` takes the columns with a role (the caption
  column) before the raw ones. Expected value:
  `'sales: 4 fields\nmeasures, real (4): Size [cm], Größe €, "a,b", R&D \'x\' "y"'`.
  Also assert the relation column's name is `Size (cm)`.
- New `test_build_uses_inner_names_and_caption_columns`, through the existing `_build`
  helper: `_build(["Size [cm]", "line\nbreak", "cr\r\nlf", "a\tb", "Region"],
  ["real", "real", "real", "real", "string"], [0] * 5)`. Assert:
  - the names of the connection relation's `<column>` elements are
    `["Size (cm)", "line_break", "cr__lf", "a_b", "Region"]`
  - the datasource's direct `<column>` elements with a `caption`, other than the
    `datatype='table'` one, map caption → name as
    `{"Size [cm]": "[Size (cm)]", "line\nbreak": "[line_break]", "cr\r\nlf": "[cr__lf]",
    "a\tb": "[a_b]"}`; `Region` has none.

Slow or integration tests: `tests/tools/test_workbook_create.py` and
`tests/test_csv_workbook.py` build real `.hyper` files with Hyper; run both files.
