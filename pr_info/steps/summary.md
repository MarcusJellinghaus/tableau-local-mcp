# Summary: CSV workbook – Tableau's inner names for headers with brackets, line breaks or tabs (#230)

## Problem

Tableau turns some characters of a CSV header into its own inner name and asks the
extract and the CSV connection for that name. `tableau_create_workbook` writes the header
unchanged, so the Data Source tab fails for `Size [cm]` (Tableau asks for `Size (cm)`) and
for headers with a line break or a tab.

| In the header | Inner name |
|---|---|
| `[` | `(` |
| `]` | `)` |
| `\r`, `\n`, `\t` | `_`, one per character (CR LF → `__`) |

Every other character stays unchanged.

## Design changes

- **One helper, `_inner_name(header) -> str`** in `csv_workbook.py`: one `str.translate`
  with a module-level table. It is the only place that knows the mapping.
- **Equal names** (`_read_csv`): the duplicate check compares
  `_inner_name(name).lower()` instead of `name.lower()`. The message is unchanged and names
  both headers as written.
- **Inner name everywhere Tableau looks the column up** (`_build_workbook`): the relation's
  `<column name>` (its object-graph copy is a `deepcopy`, so it follows), and in
  `_column_record` the `remote-name`, `remote-alias` and `local-name`. The extract's
  records are copies of the CSV records, so they follow too.
- **Extract column**: `workbook_create.py` passes the inner names to `_extract_bytes`.
  `hyper_engine.py` stays as it is.
- **Shown name**: for a header that differs from its inner name, `_build_workbook` adds a
  datasource `<column>` with `caption=<header>`. It is built by the existing
  `xml_helpers._field_column(raw)` from the relation's raw column, so role and type are the
  ones the field has today. It goes right before the template's `datatype='table'` column
  (`addprevious`). Other headers get no such column.
- New import: `csv_workbook` → `xml_helpers` (allowed by `.importlinter`: `xml_helpers` is
  in a lower layer).
- Unchanged: the packed CSV bytes, tool descriptions, `hyper_engine.py`. Workbooks made
  earlier are not repaired.

Side effect, expected: a field with a caption column is listed first in replies, e.g. in
the reply of `tableau_create_workbook` and `tableau_list_fields`.

## Files

Modified:

- `src/tableau_local_mcp/csv_workbook.py` – `_inner_name`, duplicate check, inner names
  and caption column in `_build_workbook`
- `src/tableau_local_mcp/tools/workbook_create.py` – inner names to `_extract_bytes`
- `tests/test_csv_workbook.py` – refusal tests; `_write_package` passes inner names;
  `test_special_names_come_back_unchanged` updated
- `tests/tools/test_workbook_create.py` – names in every place, caption column, sheet
  reference; `test_extract_round_trip` updated
- `docs/architecture/architecture.md` – `csv_workbook.py` entry and the import line

Created: none (besides these plan files).

## Steps

1. `_inner_name` and the duplicate check on inner names.
2. Inner names in the workbook and the extract, the caption column, docs.

## Before the merge (manual, not part of the steps)

One look in Tableau at a file made by the changed tool: sheet and Data Source tab
(repeats check 7 of #196).
