# Summary: Hyper tools read every extract of a .twbx (#114)

## Problem

A `.twbx` can hold several `.hyper` entries, usually one per datasource with an extract.
`_resolve_hyper_path` unpacks only the first entry in zip order, and the cache of unpacked
extracts is keyed by the workbook path alone. As a result, `tableau_list_hyper_tables`,
`tableau_describe_hyper_table` and `tableau_query_hyper` silently show only that first extract.

## Goal (from the issue)

- With two or more extracts, `tableau_list_hyper_tables` lists the tables of every extract.
  They are grouped under one heading per file, and the heading names the datasources that use
  the file, where the workbook says so.
- `tableau_describe_hyper_table` and `tableau_query_hyper` get an optional `extract_name`, the
  exact entry name. With several extracts and no name given, the tool returns an error that
  lists each name with its datasources.
- An unknown `extract_name` for a `.twbx` is an error that lists the available names, even
  when there is only one extract. Any `extract_name` for a `.hyper` file is an error.
- With one extract and no `extract_name`, every reply stays byte-identical to today's.

## Design changes

### Cache and temp folders (`state.py`, `hyper_engine.py`)

- New shape of `context.hyper_extracts`:
  `dict[str, tuple[FileStamp, str, dict[str, str]]]`, mapping
  workbook path → (stamp of the `.twbx`, the workbook's extract folder, {entry name: path of the unpacked `.hyper`}).
- The workbook gets one folder in the server temp folder, and each extract gets its own
  subfolder inside it. `ZipFile.extract` cleans names, so `../a.hyper`, `a.hyper` and, on
  Windows, `A.hyper` would otherwise land on the same file.
- If the `.twbx` stamp changed, or its folder is gone, one `shutil.rmtree` of the workbook
  folder deletes all of its extracts, including entries that are no longer in the package.
  The cache entry then starts empty.
- Extracts are only ever unpacked through the path `extract()` returns (architecture rule,
  unchanged).
- Describe and query unpack only the chosen entry. The list unpacks all entries.

### Engine API (`hyper_engine.py`)

| Function | Purpose |
|---|---|
| `_extract_names(filepath) -> list[str]` | `.hyper` entry names in zip order. Returns `[]` for a `.hyper` file. Raises `FileNotFoundError` if the file is missing and `ValueError` if a `.twbx` holds no extract (today's message). |
| `_datasource_labels(filepath) -> dict[str, list[str]]` | Normalised connection `dbname` (`\` → `/`) → captions of the top-level datasources that use it. Returns `{}` when `_parse_workbook` raises `ValueError` (no `.twb` entry) or `etree.XMLSyntaxError` (unreadable `.twb`). |
| `_extract_label(entry, labels) -> str` | `'Data/Extracts/a.hyper' (Orders, People)`, or `'Data/Extracts/a.hyper'` when there is no match. The list headings and the error messages both use it. |
| `_resolve_hyper_path(filepath, extract_name=None) -> str` | Checks `extract_name` and unpacks only that entry. Unchanged for a `.hyper` file without a name, and for a `.twbx` with one extract and no name. |
| `_unpack(filepath, stamp, entry) -> str` | Cache handling and the per-extract subfolder. |

`hyper_engine` newly imports `_parse_workbook` (`workbook_io`) and `lxml.etree`. Both are
allowed by the layer contract in `.importlinter`.

### Tools (`tools/hyper.py`)

- `tableau_list_hyper_tables`: one code path, one Hyper process, and one connection per file.
  A file heading and the "_no tables_" line appear only when there are two or more extracts.
  A file that fails to open makes the call fail, and the error names the entry. Today's
  per-file lines move into a helper, `_table_lines(conn)`.
- `HyperTableInput` and `HyperQueryInput` get the field `extract_name: str | None = None`, which
  is passed on to `_resolve_hyper_path`.
- Texts are corrected:
  - the `HyperFileInput.filepath` description;
  - the three tool docstrings;
  - the comment on `hyper_extracts` in `state.py`;
  - the Hyper bullets in `docs/architecture/architecture.md`.

No new modules, no new dependencies, and no change to the tool count.

## Files

Modified:

- `src/tableau_local_mcp/state.py`: cache type and comment
- `src/tableau_local_mcp/hyper_engine.py`: per-extract unpacking, extract choice, datasource labels
- `src/tableau_local_mcp/tools/hyper.py`: list grouping, `extract_name`, texts
- `docs/architecture/architecture.md`: temp-folder and extract bullets
- `tests/conftest.py`: `make_hyper` and `make_twbx` factory fixtures
- `tests/test_hyper_engine.py`: engine tests, plus `_extract_of` and `_write_twbx` adapted
- `tests/tools/test_hyper.py`: tool tests for list, describe and query
- `tests/tool_snapshot.json`: regenerated for the two tools that gain `extract_name`
- `tests/test_mcp_client.py`: `TOOL_LIST_LIMIT`, raised only if the new texts exceed it

Created: none, apart from these plan files.

## Steps

1. Engine: per-extract cache and folders, `extract_name` choice and datasource labels.
2. `tableau_list_hyper_tables` lists all extracts, grouped by file.
3. `extract_name` on `tableau_describe_hyper_table` and `tableau_query_hyper`, and the tool snapshot.
