# Step 3: The created workbook gets the extract — XML, package and tool

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_3.md` only.
> Steps 1 and 2 are done: `_typed_rows` (`csv_workbook.py`) and `_extract_bytes`
> (`hyper_engine.py`) exist. Write the tests first, then the code. Run the project's checks
> and the tests, then commit tests, code and docs in one commit.

## WHERE

- `src/tableau_local_mcp/csv_workbook.py`
- `src/tableau_local_mcp/tools/workbook_create.py`
- `tests/test_csv_workbook.py`, `tests/tools/test_workbook_create.py`
- `README.md`, `docs/architecture/architecture.md`, `docs/scope.md`

## WHAT

In `csv_workbook.py`:

```python
def _extract_entry(package_name: str) -> str:
    """Return the extract's entry in the package: `Data/Extracts/<stem>.hyper`."""

def _update_time(moment: datetime) -> str:
    """Return `moment` as `MM/DD/YYYY hh:mm:ss AM/PM`, in English whatever the system's language."""

def _build_workbook(
    caption: str, package_name: str, header: list[str], types: list[str],
    separator: str, counts: list[int], created: datetime,
) -> etree._ElementTree: ...

def _package_bytes(entries: list[tuple[str, bytes]]) -> bytes:
    """Return the bytes of a `.twbx` holding the entries in the given order."""
```

`_TEMPLATE` gains, after the table `<column datatype='table' …/>` and before `<layout>`:

```xml
<extract count='-1' enabled='true' object-id='' units='records' user-specific='false'>
  <connection access_mode='readonly' author-locale='en_US' class='hyper' dbname='' default-settings='hyper' schema='Extract' sslmode='' tablename='Extract' update-time='' username='tableau_internal_user'>
    <relation name='Extract' table='[Extract].[Extract]' type='table' />
    <metadata-records />
  </connection>
</extract>
```

and, in `<object>`, after `<properties context='' />`:

```xml
<properties context='extract'>
  <relation name='Extract' table='[Extract].[Extract]' type='table' />
</properties>
```

Update the template's comment: it no longer leaves the extract out.

## HOW

- `_build_workbook` sets on the extract connection `dbname=_extract_entry(package_name)` and
  `update-time=_update_time(created)`. The CSV relation copy goes into
  `properties[@context='']` (not just the first `properties`).
- Extract records: after the CSV records are built, for each CSV column record a `deepcopy`
  goes into `extract/connection/metadata-records`, with `parent-name` text `[Extract]`,
  `<family>` (text `package_name`) added right after `<ordinal>` (`addnext`), and
  `<approx-count>` (text `str(counts[i])`) right after `<aggregation>`. `<collation>` stays
  only where the CSV record has it (text columns).
- `tools/workbook_create.py` imports `_extract_bytes` from `hyper_engine` and `_typed_rows`,
  `_extract_entry` from `csv_workbook`. Order of work: read CSV → `_column_types` →
  `_typed_rows` → `_extract_bytes(params.filepath, header, types, typed)` → counts →
  `_build_workbook(..., counts, datetime.now())` → `_package_bytes` → `_write_new_file`.
  `_check_path`, `xb`, the deletion of a partial target and `_forget_workbook` stay.
- Reply and tool docstring unchanged (the reply still only says the CSV was copied).

## ALGORITHM

```text
typed  = _typed_rows(types, rows)
hyper  = _extract_bytes(params.filepath, header, types, typed)
counts = [len({row[i] for row in typed} - {None}) for i in range(len(header))]
tree   = _build_workbook(caption, name, header, types, separator, counts, datetime.now())
package = _package_bytes([(f"{stem}.twb", workbook_bytes(tree, b"")),
                          (f"Data/{name}", data), (_extract_entry(name), hyper)])
_write_new_file(target, params.filepath, package)
```

## DATA

- `_extract_entry("Places 2025.csv")` → `"Data/Extracts/Places 2025.hyper"`.
- `_update_time(datetime(2026, 12, 24, 19, 2, 6))` → `"12/24/2026 07:02:06 PM"`;
  midnight → `12:… AM`, noon → `12:… PM`.
- Package entries in order: `sales.twb`, `Data/sales.csv`, `Data/Extracts/sales.hyper`.

## TESTS

The workbook check accepts a file without the extract's records, relation, `dbname` or
`<properties context='extract'>`, so these are asserted directly.

`tests/test_csv_workbook.py`:

- Change `_write_package` to the new signatures and to pack an extract entry (the bytes of
  `_extract_bytes` for its header and types) under `_extract_entry("sales.csv")`.
- Replace `test_tree_has_no_extract_and_no_thumbnails` by a test that the tree has one
  enabled `<extract>` placed after the table `<column>` and before `<layout>`, no
  `<thumbnails>`, the connection with `class='hyper'`, `dbname` equal to the entry,
  `update-time` as given, the relation `[Extract].[Extract]`, and
  `<properties context='extract'>` with that relation next to `<properties context=''>`.
- Records: one extract record per column, in order; each equals its CSV record except
  `parent-name` `[Extract]`, `<family>` after `<ordinal>` and `<approx-count>` after
  `<aggregation>`; `<collation>` only for text columns.
- `_update_time`: the example above, midnight and noon.
- `test_package_holds_the_workbook_and_the_csv`: the entry list now ends with
  `Data/Extracts/sales.hyper`; the CSV is still byte for byte the original.
- Every direct call to `_build_workbook` in `tests/test_csv_workbook.py` moves to the new
  signature with the `counts` and `created` arguments: `_write_package`, the two calls in
  `test_two_builds_have_different_ids` and the test that replaces
  `test_tree_has_no_extract_and_no_thumbnails`.
- Beyond that, adjust `test_built_package_passes_the_check_and_lists_its_fields` and
  `test_two_builds_have_different_ids` only where the describe output or the count of ids
  changes because of the extract.

`tests/tools/test_workbook_create.py`:

- `test_end_to_end`: the entry list becomes
  `["sales.twb", "Data/sales.csv", "Data/Extracts/sales.hyper"]`.
- Round trip: a CSV with semicolons, the columns `Order Date`, `Size [cm]`, `Größe €`,
  `Note`, an empty cell, cells with only spaces in a number and a text column and a blank
  line. After `tableau_create_workbook`: `check_file(path) == []`;
  `tableau_list_hyper_tables` shows `"Extract"."Extract": 4 columns, <n> rows`;
  `tableau_describe_hyper_table` shows the types `DATE`, `DOUBLE`, `TEXT`, NULL for the
  empty cells and the spaces kept in the text column; with `field="Größe €"` it lists the
  values (this goes through the extract records and `dbname`). The CSV puts its empty
  cells and its cells with only spaces within the first 3 data rows:
  `tableau_describe_hyper_table` shows only the first 3 rows (`LIMIT 3`), and the NULL and
  kept-spaces assertions must be visible in its reply.
- A CSV with only a header: the file is created, `check_file` is clean, the extract has
  0 rows.
- A failed build (monkeypatch `hyper_engine.Inserter` as in step 2): the tool's message
  holds no temporary path and `new.twbx` doesn't exist.
- Run the whole test suite; fix expectations that change only because the created file now
  has an extract.

Slow or integration tests: the round-trip, header-only and end-to-end tests start Hyper.

## Docs

- `README.md`: the line of `tableau_create_workbook` (it also writes an extract with the
  CSV's rows; ids of 17 digits lose precision, since numbers are stored as real — decision
  9), and the Hyper API line: "reads and writes `.hyper` extract files".
- `docs/architecture/architecture.md`: the `csv_workbook` and `hyper_engine` lines, and in
  "Data flow" the order of work of `tableau_create_workbook`, the per-call temp folder and
  its own Hyper error message without a path.
- `docs/scope.md`: one sentence: creating a workbook writes its first extract; refreshing
  extracts stays outside.
