# Summary: `tableau_create_workbook` writes a `.hyper` extract (#223)

## Goal

Tableau Public refuses a workbook whose datasource is not an extract (error 3C242D89).
`tableau_create_workbook` therefore also writes a `.hyper` extract with the CSV's rows and
connects the datasource to it. The CSV stays packed, so Tableau's Data Source page still finds
it. The workbook check warns about files of the current version, which read the packed CSV
without an extract. Decision 5 of #144 (no extract) is replaced; all decisions of #223 apply.

## Architectural / design changes

- **Division of labour (decision 7), `.importlinter` unchanged.**
  - `csv_workbook` (core layer): the CSV rules (blank lines, `inf`, typed cells, nulls) and
    all XML. The fixed parts of the extract XML live in `_TEMPLATE`; `_build_workbook` fills
    in only `dbname`, `update-time` and one record per column.
  - `hyper_engine`: one new function `_extract_bytes(given, names, types, rows) -> bytes`. It
    knows nothing about CSV: it gets typed values and returns the bytes of the `.hyper` file.
  - `tools/workbook_create`: calls both in this order: read CSV → types → typed rows →
    extract bytes → tree → package in memory → write with `xb`. Tools may import
    `hyper_engine` already (`tools/hyper.py` does).
- **Extract records are copies.** Each extract record is a `deepcopy` of the column's CSV
  record with three changes: `parent-name` `[Extract]`, `<family>` after `ordinal`,
  `approx-count` after `aggregation`. No second record builder.
- **Temporary files.** `_extract_bytes` builds the file in its own
  `tempfile.TemporaryDirectory(dir=_server_temp_dir(), ignore_cleanup_errors=True)`, reads
  the bytes after the connection is closed, and the folder is deleted also after an error.
  Hyper is started through `_get_hyper_process` (telemetry off, log folder).
- **Errors.** A `HyperException` while building becomes our own message
  `Could not build the extract for '<target>'; nothing was written.` without Hyper's text,
  so no temporary path can reach the caller. `_hyper_failure` is not used. A `ValueError`
  from `Inserter` is a bug in the typed rows and is not caught.
- **Package.** `_package_bytes(entries)` takes a list of `(name, bytes)` pairs. Entries, in
  order: `<stem>.twb`, `Data/<name>.csv`, `Data/Extracts/<name stem>.hyper`.
- **Workbook check.** `data_file_findings` (`checks/package.py`): a datasource without an
  enabled extract whose relative live file *is* packed gets a new `warning` of kind
  `data-file`. Missing live files keep their existing warning.
- **Reply and tool description unchanged** (decision 3). The tool description snapshot and
  `TOOL_LIST_LIMIT` stay untouched.

### Small rules (decisions 8–14)

| Rule | Where | How |
|---|---|---|
| Blank lines skipped | `_read_csv` | `rows = [r for r in rows[1:] if r]`; a blank first row is still refused |
| `inf` keeps a column text | `_column_types` | `real` only if also `math.isfinite(float(v))` for every value |
| Empty / missing cells → null | `_typed_rows` | every column |
| Cells with only spaces | `_typed_rows` | null in `date` / `real`, kept as is in `string` |
| Types | `_typed_rows` | `date` → `datetime.date`, `real` → `float`, `string` → `str` |
| `approx-count` | tool | `len({row[i] for row in typed} - {None})`: exact distinct non-null count of typed values |
| Hyper types | `_extract_bytes` | `DATE`, `TEXT` with `collation='en_GB'`, `DOUBLE`; all nullable |
| Writing rows | `_extract_bytes` | `Inserter`, not `COPY` |
| `update-time` | `_update_time(t)` | `t.strftime("%m/%d/%Y %I:%M:%S ") + ("AM" if t.hour < 12 else "PM")`, local time of creation |

## Files

Modified:

- `src/tableau_local_mcp/csv_workbook.py`: blank lines, `inf`, `_typed_rows`, `_update_time`,
  `_extract_entry`, extract XML in `_TEMPLATE` and `_build_workbook`, `_package_bytes(entries)`
- `src/tableau_local_mcp/hyper_engine.py`: `_extract_bytes`
- `src/tableau_local_mcp/tools/workbook_create.py`: the new order of work
- `src/tableau_local_mcp/checks/package.py`: the new warning
- `tests/test_csv_workbook.py`
- `tests/test_hyper_engine.py`
- `tests/tools/test_workbook_create.py`
- `tests/checks/test_check_data_files.py`
- `README.md`, `docs/architecture/architecture.md`, `docs/scope.md`

Created: none (no new modules, no new test files).

## Steps

1. CSV rules: blank lines, `inf`, `_typed_rows` — [step_1.md](./step_1.md)
2. `_extract_bytes` in `hyper_engine` — [step_2.md](./step_2.md)
3. Extract XML, package and tool, plus docs — [step_3.md](./step_3.md)
4. The workbook check's new warning — [step_4.md](./step_4.md)

Step 3's parts can't be split: an extract in the XML without the `.hyper` in the package, or
the reverse, fails the workbook check. Step 4 comes last: before step 3 every created workbook
would get the new warning.

## Before the merge (not a code step)

Repeat the checks of #196 in Tableau on the issue's branch (see the issue).
