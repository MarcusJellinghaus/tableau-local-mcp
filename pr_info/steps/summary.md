# Summary: check a workbook (#125)

## Goal

One workbook checker in `src/`, used by three callers:

- the read-only MCP tool `tableau_check_workbook` (unsaved edits or the file),
- the command `tableau-local-mcp check <files>` (CI),
- the tests (they used `tests/workbook_check.py` until now).

The issue text, its Constraints and its Decisions table are part of this plan: each step
names the decisions it implements by number.

## Architectural / design changes

1. **New subpackage `tableau_local_mcp/checks/`** in the lowest import layer
   (`formula_text | checks` in `.importlinter`). Because it sits in the lowest layer
   beside `formula_text`, it can import nothing else from the package. So it stays
   independent of the code that changes workbooks, and a shared mistake can't hide.
   Inside the subpackage the modules import each other freely.
2. **Findings instead of strings.** Every check returns `Finding(severity, kind, owner,
   message)`: `severity` is `"problem"` or `"warning"`, `kind` selects the repair hint,
   `owner` is the sheet, dashboard, action, field, `workbook` or `package`. `key` =
   (kind, owner, message) has no line numbers and no element positions; it is what disk
   and memory are compared by (decision 9). #141 gets severity and old/new from it
   (decision 1).
3. **Two entry points.**
   - `read_package(path)` reads the file once: the zip, the one `.twb`, and the XML
     parsed with the server's parser limits. It returns
     (root or None, zip entry names or None, file-level findings).
   - `check_root(root, entries)` copies the tree, cleans the `_.fcp.` names on the copy
     (decision 2), runs every tree check and returns all findings, duplicates kept.
   - `check_file(path)` is both together. The MCP tool calls `check_root` on the
     in-memory tree, with the entries of the zip on disk.
4. **Report module** `checks/report.py`: `compare(disk, memory)` by counting keys,
   grouped lines for the MCP reply (#96), and the repair-hint table `HINTS` from kind to
   tool (decision 13).
5. **Command dispatch in `__main__.py`.** A dict of command name to module path. A
   command is imported only when it is called, and `server` only in server mode, so
   `check` doesn't pay for importing the server. #126 and #92 each add one entry
   (decision 14). `check` lives in `checks/command.py`, with its own argparse parser and
   no `--project-dir`.
6. **New tool module** `tools/workbook_check.py`. It reads the cache directly, so it never
   calls `_check_unchanged` and never discards unsaved edits.
7. **Documented rule exceptions:** commands may print to stdout and read any path. Only
   the MCP server keeps those two rules.

## Choices made where the issue leaves room

- Schema validation always uses the newest packaged XSD (as today). `source-build`
  decides only the severity: a readable release outside 2026.1–2026.3 (`0.0.0` of the
  test fixture `SCHEMA_TWB` included) makes schema findings warnings; a missing or
  unparsable one keeps them problems (decision 5).
- Schema findings carry no line number. They name the owner and the element path
  without positions, the same for disk and memory.
- The comparison with an original file (decision 16) stays a function of its own,
  `checks/package.py: package_changes`. It lives in `src/` because seven test modules
  use it.
- Data-file paths are checked only when they are relative (an absolute path points
  outside the package by design); URLs (`://`) are skipped.
- The command prints one line per finding (not grouped); the MCP tool groups.

## Files

Created:

| Path | Content |
|---|---|
| `src/tableau_local_mcp/checks/__init__.py` | package docstring only |
| `src/tableau_local_mcp/checks/findings.py` | `Finding`, `Severity`, `problems()` |
| `src/tableau_local_mcp/checks/read.py` | `read_twb`, `read_package`, `clean_fcp`, parsers |
| `src/tableau_local_mcp/checks/structure.py` | schema, names/windows, zones, manifest checks |
| `src/tableau_local_mcp/checks/references.py` | shelves, filters, sorts, encodings, formulas, actions, new reference checks |
| `src/tableau_local_mcp/checks/package.py` | zip checks, data files, `package_changes` |
| `src/tableau_local_mcp/checks/run.py` | `check_root`, `check_file` |
| `src/tableau_local_mcp/checks/report.py` | `HINTS`, `compare`, `group_lines`, `report` |
| `src/tableau_local_mcp/checks/command.py` | `run(argv) -> int` for `check` |
| `src/tableau_local_mcp/tools/workbook_check.py` | `tableau_check_workbook` |
| `tests/check_samples.py` | `SAMPLE`, `DS`, `TABLE` and the XML snippets, imported directly |
| `tests/checks/test_checks.py` | the moved `tests/test_workbook_check.py` |
| `tests/checks/test_check_fcp.py`, `test_check_severity.py`, `test_check_references.py`, `test_check_data_files.py`, `test_check_server_parser.py`, `test_check_report.py`, `test_check_hints.py`, `test_check_command.py` | new tests |
| `tests/tools/test_workbook_check_tool.py` | tests of the MCP tool |

Deleted: `tests/workbook_check.py`, `tests/test_workbook_check.py` (moved).

Modified:

- `src/tableau_local_mcp/__main__.py` (dispatch), `src/tableau_local_mcp/server.py`
  (registration import of the new tool module)
- `.importlinter`
- `tests/llm_test_run.py`, `tests/llm_test_setups.py`, `tests/test_field_uses_scan.py`,
  `tests/test_llm_test_run.py`, `tests/tools/test_calc_field_formulas.py`,
  `tests/tools/test_calc_field_modify.py`, `tests/tools/test_calc_field_modify_copies.py`,
  `tests/tools/test_sorts.py`, `tests/tools/test_table_calc_formulas.py`,
  `tests/tools/test_workbook.py` (imports)
- `tests/conftest.py` (the `damage`/`damage_rich` fixtures, built on `tests/check_samples.py`)
- `tests/test_server.py`, `tests/test_mcp_client.py` (tool count),
  `tests/tool_snapshot.json`, `tests/description_snapshot.json`
- `README.md`, `docs/architecture/architecture.md`,
  `src/tableau_local_mcp/schemas/README.md`, `tests/LLM_TEST_PLAN.md`

## Steps

1. Move the checker to `checks/` with findings; tests and docs follow.
2. Clean `_.fcp.` names on a copy before every check.
3. Schema findings: owner and path as place, severity from `source-build`.
4. New reference checks (decision 3).
5. Data-file checks (decision 4).
6. Files only the server's parser refuses (decision 15).
7. Report: comparison, grouping, repair hints, each hint proven.
8. MCP tool `tableau_check_workbook`.
9. Command `tableau-local-mcp check` and the subcommand dispatch.
