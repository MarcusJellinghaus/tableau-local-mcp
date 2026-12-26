# Summary — #104: show the real data source and Tableau version, hide user names and folders

## Goal

`tableau_read_workbook_structure` shows where each datasource's data really comes from and
which Tableau release saved the file, in a compact form. `tableau_modify_connection` stops
printing user names and the folders of absolute paths.

Expected reply for `tests/sample_workbooks/basic/demo.twbx` (164 characters, no trailing newline):

```
Saved by Tableau 2026.3.3 (file format 18.1)
Datasources (1):
demo (federated.07fu49913oy1311csguh715cu05l): textscan demo.csv, with extract
Worksheets (1):
Sheet 1
```

Datasource with several connections:

```
Sales (federated.x): with extract, 2 calculated fields
  postgres db.example.com:5432 sales
  textscan orders.csv
```

## Architectural / design changes

- **New core module `datasource_info.py`** (flat, beside `xml_helpers.py`). It *reads* a
  datasource; it never formats text. Tool modules can't import each other, and #126
  (`describe`) needs the same data, so the reading part is core.
  - `_safe_path(value)`: the path rule, in one place. A relative path stays as it is; an
    absolute one (drive letter, leading `/` or `\`, or containing `://`) is cut to the part
    after its last `/` or `\`. A trailing slash therefore gives `""`, which is skipped like
    any empty value. Same result on every OS: a regex, no `os.path` / `ntpath`.
  - `_shown_value(attr, value)`: what a reply may show of one connection value. `username`
    → `""`; `server`, `dbname`, `filename` (the only path-attribute list) pass `_safe_path`;
    anything else unchanged. Used by the modify reply and by `_read_datasource`, so
    connection attributes reach a reply only through this module.
  - `_real_connections(ds)`: the inner `<connection>` of every named connection of a
    federated datasource, else the datasource's own `<connection>`; direct children only,
    so an extract's connection never counts as the source. A bare federated connection
    without named connections gives `[]`.
  - `_read_datasource(ds) -> DatasourceInfo` (step 2): name, caption, connections, extract
    state and number of calculated fields.
  - **Allow list by construction:** only `class`, `filename`, `server`, `port`, `dbname`,
    `server-ds-friendly-name` and `<repository-location site>` are ever read. User names,
    passwords, tokens, `oauth*`, connect strings and initial SQL are never touched;
    `directory`, schema and warehouse aren't read either. Every connection attribute read passes
    `_shown_value`, so every user of the module gets safe values.
  - Connection kind is a property derived from the stored attributes: `sqlproxy` →
    published; `filename` set → file; `server` or `dbname` set → database; else class only.
- **Layering:** `datasource_info` goes into the bottom layer of `.importlinter` (it imports
  only `re`, `dataclasses`, `lxml`). One line in `docs/architecture/architecture.md`, plus
  the rule that connection attributes reach a reply only through this module.
- **Formatting stays in `tools/workbook.py`:** small private helpers turn a `DatasourceInfo`
  into lines; the tool assembles the version line and the lists.
- **`_target_connection`** uses `_real_connections`; its errors and its fallback to a bare
  federated connection stay as they are.
- **`tableau_modify_connection` reply:** one rule for every attribute: if `_shown_value`
  gives `""` for the old or the new value (always for `username`; a path that cuts to nothing),
  the line is `- <attr> changed`, else ``- <attr>: `old` → `new` ``.

## Behaviour decisions not spelled out in the issue

- A bare `<connection class='federated'/>` → `no connection` in the overview (falls out of
  `_real_connections` returning `[]`); `tableau_modify_connection` still edits it.
- Extract switched off → `extract switched off`, with or without other connections.
- Several connections and nothing else on the datasource's line → the line ends with the
  colon (`Sales (federated.x):`), followed by the connection lines.
- `1 calculated field`, `2 calculated fields`.
- Label: `caption (name)`; just `name` when the caption is missing or equal to it.

## Files

Created:

- `src/tableau_local_mcp/datasource_info.py`
- `tests/test_datasource_info.py`

Modified:

- `src/tableau_local_mcp/tools/workbook.py` — `_target_connection`,
  `tableau_modify_connection`, `tableau_read_workbook_structure` and their docstrings
- `.importlinter` — new module in the bottom layer
- `docs/architecture/architecture.md` — module line and rule
- `tests/tools/test_workbook.py` — replaced structure tests, new structure, story, marker
  and modify tests
- `tests/test_mcp_client.py` — `test_log_file_holds_no_tool_parameters` checks
  `username changed`; `TOOL_LIST_LIMIT` only if the new docstrings exceed it

## Steps

1. [step_1.md](./step_1.md) — core module with the path rule, `_shown_value` and the real connections;
   `_target_connection` and `tableau_modify_connection` use it.
2. [step_2.md](./step_2.md) — `_read_datasource` and the new
   `tableau_read_workbook_structure` reply.
