# Summary: Split 3 — read-only analysis tools by topic (#25)

Part of epic #9 (split `server.py` into modules under 600 lines). Follows split 2 (#24).

## Goal

Move the five read-only analysis tools out of `src/tableau_local_mcp/server.py` into topic
modules under `src/tableau_local_mcp/tools/`. Each tool moves with its input model and the
private helper only it uses. Code moves unchanged. 80 tools, behaviour unchanged.

## Architectural / design changes

- **Before:** `server.py` holds one "Tier 1: Read-Only Analysis Tools" block with five input
  models, two private helpers and five tools.
- **After:** that block is gone. Each tool lives in its topic module:

  | Module | Symbols (move order) |
  |--------|----------------------|
  | `tools/custom_sql.py` | `CustomSqlInput`, `tableau_list_custom_sql` |
  | `tools/field_dependencies.py` | `FieldDependenciesInput`, `tableau_get_field_dependencies` |
  | `tools/actions.py` | `ListActionsInput`, `tableau_list_actions` |
  | `tools/filters.py` | `ListFiltersInput`, `_parse_filter_element`, `tableau_list_filters` |
  | `tools/tooltips.py` | `ListTooltipsInput`, `_extract_tooltip_text`, `tableau_list_tooltips` |

- **Registration:** a tool registers on the shared `mcp` instance (`tableau_local_mcp.app`) when
  its module is imported. `server.py` imports every tool module through one parenthesised
  import with `# noqa: F401`; each step adds its topic.
- **Import direction unchanged:** `server` → `tools.<topic>` → core modules (`app`,
  `workbook_io`). Tool modules never import `server` or each other.
- **Checker exceptions move with the code:** each new module carries its own header lines
  (`# mypy: ignore-errors`, `# ruff: noqa: <codes>`). `server.py` drops `SIM110`, which fires
  only in the field-dependencies tool.
- **Not moved:** `_resolve_field_ref` stays in `server.py` (it belongs to the write tool
  `tableau_set_tooltip`, split 5, #27).
- `actions.py` and `tooltips.py` get write tools in later splits. `filters.py` stays as
  created here; split 7 (#29) puts the filter write tools in modules of their own.

## Files

Created:
- `src/tableau_local_mcp/tools/custom_sql.py`
- `src/tableau_local_mcp/tools/field_dependencies.py`
- `src/tableau_local_mcp/tools/actions.py`
- `src/tableau_local_mcp/tools/filters.py`
- `src/tableau_local_mcp/tools/tooltips.py`

Modified:
- `src/tableau_local_mcp/server.py` — symbols removed, registration import extended, empty
  banners removed, `SIM110` removed from the header.

Not modified: tests (none reference the moved symbols), `tests/tool_snapshot.json`,
`docs/architecture/architecture.md`, README, `.claude/CLAUDE.md`, `.large-files-allowlist`.

## Shared procedure (every step)

One step = one module = one commit. Every step file repeats this procedure with its own values.

1. `move_symbol(source_file="src/tableau_local_mcp/server.py", symbol_names=[<move order>],
   dest_file=<module>, dry_run=True)`. Check that the moved class and function bodies are
   unchanged. If the tool changes something inside moved code, move that piece by hand
   instead. Run `git status` afterwards: a dry run can leave the destination file behind.
2. Run the same call without `dry_run`.
3. New module: add at the top the header lines, then the one-line module docstring (format
   as in `tools/calc_fields.py`). Keep the imports `move_symbol` wrote. If one is unused,
   delete it; never suppress it with `F401`.
4. `server.py`: restore the full registration import `from tableau_local_mcp.tools import (...)`
   (`move_symbol` deletes it), add the new topic, and remove the tool's banner that is now
   empty.
5. Checks the issue requires before each commit:
   - Run the formatter.
   - `run_ruff_check(select=["F401"], extra_args=["--ignore-noqa"], target_directories=["src"])`:
     in `server.py` only the registration names may remain.
   - `run_pytest_check(extra_args=["tests/test_tool_snapshot.py"])` on its own. It imports
     `server` and compares a name-keyed snapshot, so passing proves the 80 tools and the
     registration import.
   - The project's other checks per its rules; all tests green, test count unchanged.
6. Review the compact diff (`git diff`): only moved lines, header lines, docstring, the
   registration import and banner removals change.
7. Commit with `git_commit(paths=[...])` (the new module and `server.py`).

After step 5 also run `check_file_size(max_lines=600)`.

## TDD note

This is a pure move: no new behaviour, so no new tests. The existing tool snapshot test is the
guard for registration and schemas; ruff `F821` shows a missing import.
