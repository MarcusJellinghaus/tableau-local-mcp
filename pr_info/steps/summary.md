# Summary: create a new workbook from a CSV file (#144)

## Goal

A new tool `tableau_create_workbook` turns one CSV file into a new `.twbx`, so an LLM can start a
dashboard without Tableau Desktop. The package holds a byte-for-byte copy of the CSV, one
datasource with the CSV's columns and one empty sheet `Sheet 1`. All existing tools work on it
straight away. The file is written at once and never overwrites an existing file.

The issue (#144) holds the full list of decisions (types, separator, encoding, header, names,
template, version); every step follows them.

## Architectural / design changes

- **One new core module, one new tool module.** CSV reading, type detection, the template, the
  tree building and the package bytes live in the core module
  `src/tableau_local_mcp/csv_workbook.py`; the tool module
  `src/tableau_local_mcp/tools/workbook_create.py` holds the input model, the tool, the file
  write and the reply, and imports the helpers. The split keeps every step green: a module under
  `tools/` needs a registered tool and a `CLIENT_CASES` row (`tests/test_tool_failures.py`), so
  the tool module appears only in step 4, while steps 2 and 3 build and test the helpers.
  `.importlinter` (exhaustive layers) gets `csv_workbook` in the layer of `workbook_io` and
  `field_columns`, above `twb_writer` and `formula_text`, which it imports.
- **Template as a Python string.** `*.twb` is gitignored and workbooks must not be committed, so
  the template is the constant `_TEMPLATE` in `csv_workbook.py`, not a `.twb` file. It is the
  structure of `demo.twb` (sample `tests/sample_workbooks/basic/demo.twbx`) without the extract,
  its `<properties context='extract'>` and the thumbnails, with no per-column parts. The columns,
  metadata records and ids are added with lxml, so names are escaped by the XML library, not by
  string formatting.
- **An exception to "only `tableau_save_workbook` writes".** `tableau_create_workbook` writes a
  new file directly: the package is built in memory, then written through `open(target, "xb")`,
  so an existing file is never replaced; a partial file is deleted after an error. Cache and save
  code are unchanged; later tools read the new file from disk like any other.
- **Reply reuses existing helpers.** The fields of the built tree are read with
  `_datasource_fields` / `_field_labels` (`field_columns.py`), the same as
  `tableau_list_fields`, so roles and types in the reply match what that tool shows. They are
  listed with `_fit_groups` (`reply_stop.py`). No role is written into the workbook.
- **`_check_path` knows data files.** For `.csv` the type message says "is not a data file"; the
  backup message (`.bak`) is only given for workbook and extract paths.
- **Server instructions** gain one clause: `tableau_create_workbook` writes its new file at once.
- **No schema case.** `tests/schema_cases` starts every case from an existing workbook, which
  this tool doesn't use. Its own tests run `tests/workbook_check.py::check_workbook`, which holds
  the schema check. The architecture rule notes the exception.

## Files

Created:

- `src/tableau_local_mcp/csv_workbook.py`: CSV reading, types, template, tree, package bytes
- `src/tableau_local_mcp/tools/workbook_create.py`: the input model, the tool, write and reply
- `tests/test_csv_workbook.py`: CSV reading, types, tree, package
- `tests/tools/test_workbook_create.py`: the tool

Modified:

- `.importlinter`: `csv_workbook` in the layers contract
- `src/tableau_local_mcp/workbook_io.py`: `_check_path` wording for `.csv`
- `src/tableau_local_mcp/server.py`: import `workbook_create`
- `src/tableau_local_mcp/app.py`: one clause in `INSTRUCTIONS`
- `tests/test_workbook_io.py`: `_check_path` with `.csv`
- `tests/test_tool_labels.py`: the new tool writes without `_store_workbook(`
- `tests/test_project_dir.py`: `EXTRA_ARGS` and the type message of the new tool
- `tests/test_mcp_client.py`: `EXPECTED_TOOL_COUNT`, `TOOL_LIST_LIMIT` if needed
- `tests/test_server.py`: `EXPECTED_TOOL_COUNT`
- `tests/test_tool_failures.py`: `CLIENT_CASES` row for `workbook_create`
- `tests/test_instructions.py`: `tableau_create_workbook` in the instructions check
- `tests/tool_snapshot.json`, `tests/description_snapshot.json`: regenerated
- `README.md`: tool list and counts
- `docs/architecture/architecture.md`: tool count, the write rule, data flow, schema-case note,
  the core module `csv_workbook.py` and its imports
- `tests/LLM_TEST_PLAN.md`: LIMIT-05 and the coverage table

## Steps

1. `_check_path` wording for data files
2. CSV reading and type detection (core module `csv_workbook.py`)
3. Template, tree building and package bytes (`csv_workbook.py`)
4. The tool `tableau_create_workbook`: write, reply, registration, guard tests, snapshots
5. Documentation
