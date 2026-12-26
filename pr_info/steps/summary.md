# Summary: check the file type in one place (#102)

## Goal

Every tool refuses a wrong file type with the same `ToolFailure` message, naming the path as the
caller gave it. Extensions are accepted in any letter case, including the names inside a `.twbx`.
A path outside the project folder gets the path message first, in every tool.

| Case | Message |
|---|---|
| Workbook tools: any other type, no extension, a folder | `'demo.csv' is not a workbook: a .twb or .twbx file is needed` |
| Hyper tools: the same cases, also a `.twb` | `'demo.csv' is not an extract: a .hyper or .twbx file is needed` |
| Every tool: a `.bak` file | `'demo.twbx.<date>.bak' is a backup: copy it to a new name with its original extension (.twb or .twbx) first` |

## Architectural / design changes

- **One check, in `_check_path`** (`workbook_io.py`). Every tool already calls it (through
  `_parse_workbook`, `_store_workbook`, the save tool and the Hyper helpers). After
  `normalize_path` it looks at the suffix of the **resolved** path, lower-cased:
  `.bak` → backup message; not in the allowed types → type message.
  Order: path → type → existence.
- **Allowed types are a plain tuple argument**: `_check_path(filepath, types=_WORKBOOK_TYPES)`.
  The default `_WORKBOOK_TYPES = (".twb", ".twbx")` keeps all workbook callers unchanged.
  `_HYPER_TYPES = (".hyper", ".twbx")` (`hyper_engine.py`) is passed at the three Hyper calls:
  `_extract_names`, `_resolve_hyper_path`, `tableau_list_hyper_tables`. The noun of the message
  is `"an extract"` when `.hyper` is allowed, else `"a workbook"`.
  `_datasource_labels` keeps the workbook default (it only gets a `.twbx`).
- **The 32 copied `filepath` validators are deleted**: 29 workbook ones (`models_common.py` and
  16 tool modules), 3 in `tools/hyper.py`. Validators of other fields stay.
- **`WorkbookPath` strips the path** with `StringConstraints(strip_whitespace=True)`, which takes
  over the strip from the rename tool's validator. The listed tool schemas stay the same
  (`tests/tool_snapshot.json` guards this).
- **Names inside a `.twbx` in any letter case**: `_twb_entry_name` (`workbook_io.py`) and the
  `.hyper` entry filter in `_extract_names` (`hyper_engine.py`) compare lower-cased names.
- **Unchanged**: the cache key, the backup name, the zip branch of save, and every check of the
  file content (#88).

## Files

Created:
- `tests/test_workbook_io.py`: `_check_path` type checks, a `DEMO.TWB` entry inside a `.twbx`
- `tests/test_models_common.py`: `WorkbookPath` strips the path

Modified:
- `src/tableau_local_mcp/workbook_io.py`: type check in `_check_path`, `_WORKBOOK_TYPES`,
  `_twb_entry_name`
- `src/tableau_local_mcp/hyper_engine.py`: `_HYPER_TYPES`, passed to `_check_path`; entry filter
- `src/tableau_local_mcp/models_common.py`: `WorkbookPath` strips; 2 validators removed
- `src/tableau_local_mcp/tools/hyper.py`: `_HYPER_TYPES` in `tableau_list_hyper_tables`;
  3 validators removed
- `src/tableau_local_mcp/tools/`: `actions.py`, `analysis_visuals.py`, `calc_fields.py`,
  `custom_sql.py`, `field_dependencies.py`, `field_organization.py`, `filters.py`,
  `filters_datasource.py`, `formatting.py`, `groups_bins.py`, `parameters.py`, `sets.py`,
  `tooltips.py`, `workbook.py`, `worksheets_create.py`, `worksheets_manage.py`: validators removed
- `tests/test_project_dir.py`: all-tools type test, no-validator test
- `tests/test_hyper_engine.py`: `_check_path` on a `.hyper` passes `_HYPER_TYPES`; a
  `Data/X.HYPER` entry is found by `_extract_names`
- `tests/tools/test_workbook.py`: edit and save under `UPPER.TWBX`
- `tests/tools/test_hyper.py`: `tableau_list_hyper_tables` accepts `.HYPER`
- `tests/test_mcp_client.py`: validation error through an empty `filepath`
- `docs/architecture/architecture.md`: data flow, the type check

## Steps

1. Type check in `_check_path`, Hyper types at the three Hyper calls, architecture doc.
2. Names inside a `.twbx` in any letter case.
3. Remove the copied `filepath` validators; `WorkbookPath` strips the path.
