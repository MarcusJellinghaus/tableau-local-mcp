# Split 4: worksheets (#26)

Moves 12 worksheet tools and their input models out of `src/tableau_local_mcp/server.py` into four tool modules. The code moves unchanged. There are 80 tools before and after, and their behaviour does not change.

Shared rules: epic #9 and `.claude/knowledge_base/refactoring_principles.md`.

## Architectural / design changes

- **Before:** the 12 worksheet tools live in `server.py` (~9,000 lines), and each input model sits far from its tool.
- **After:** four modules under `src/tableau_local_mcp/tools/`. Each input model sits directly above its tool. The modules import the core modules (`app`, `state`, `workbook_io`, `xml_helpers`, `models_common`), never `server`.
- **Registration:** a tool registers with `mcp` only when its module is imported. `server.py` imports all tool modules in one parenthesised block, `from tableau_local_mcp.tools import (  # noqa: F401 ...)`. This split adds four names to that block.
- **Checker exceptions:** each new module starts with its own header lines (`# mypy: ignore-errors`, `# ruff: noqa: ...`, optional `# pylint: disable=...`). Clean-up #33 deletes them later. The `server.py` header does not change.
- **No new helpers.** The four shared helpers these tools use are already in `xml_helpers.py`. The nested `_resolve_field_ref` inside `tableau_modify_worksheet` stays local to that function.
- **Not part of this split:** worksheet format, theme, annotations, legend and totals (split 5, #27), `tableau_build_layout_tree` (split 6, #28), worksheet filters and sorts (split 7, #29). No change to `docs/architecture/architecture.md`, `README.md` or `.claude/CLAUDE.md`.

## Files

| File | Change |
|---|---|
| `src/tableau_local_mcp/tools/worksheets_create.py` | new (step 1) |
| `src/tableau_local_mcp/tools/worksheets_modify.py` | new (step 2) |
| `src/tableau_local_mcp/tools/worksheets_manage.py` | new (step 3) |
| `src/tableau_local_mcp/tools/worksheets_combo.py` | new (step 4) |
| `src/tableau_local_mcp/server.py` | code moved out, banners removed, registration block extended (every step), `import copy` dropped (step 1) |
| `tests/test_round_trips.py` | imports `tableau_create_worksheet` and `CreateWorksheetInput` from `worksheets_create` (step 1) |

No new folders. `src/tableau_local_mcp/tools/__init__.py` already exists.

## Per-step routine

Each step is one commit and follows this routine. The step file supplies the symbols, the header lines, the banners and any extra edits.

1. **Dry run:** `move_symbol(source_file="src/tableau_local_mcp/server.py", symbol_names=[...], dest_file=..., dry_run=True)`, with the symbols in exactly the order the step lists (each model directly before its tool).
   - Check that the moved class and function bodies are byte-identical.
   - If the tool would change something inside moved code, move that one piece by hand instead (whole top-level statements, unchanged).
   - Afterwards, check `git status` and delete any destination file the dry run left behind.
2. **Move:** the same call with `dry_run=False`.
3. **Hand edits:**
   - Put the step's header lines at the very top of the new module, then a one-line module docstring (layout as in `src/tableau_local_mcp/tools/sets.py`).
   - `move_symbol` deletes the registration import block from `server.py`. Restore it in full, with every topic from earlier splits, and add this step's topic in alphabetical order. The `# noqa: F401` stays on the first line.
   - Remove the step's section banners (for `# ===` banners, all three comment lines), but only if nothing is left under them.
   - Leave in place any import that `move_symbol` puts into a new module, except the ones the step tells you to delete.
4. **Format:** `run_format_code`. It also sorts the imports `move_symbol` wrote.
5. **Checks (all required by the issue):**
   - `run_ruff_check(select=["F401"], extra_args=["--ignore-noqa"], target_directories=["src"])`: only the registration names in `server.py` may be reported.
   - `run_pytest_check(extra_args=["tests/test_tool_snapshot.py"])` on its own. It must pass, with the snapshot unchanged. This run is the proof that a fresh import of `tableau_local_mcp.server` lists 80 tools: it compares the exact tool-name set against the snapshot. A full run can't prove it, because test files import tool modules directly.
   - Full test run: all green, test count unchanged.
   - `check_file_size(max_lines=600)`: passes for the new module.
   - Plus the project's usual checks. The header lines must list exactly the codes that fire, no more and no fewer.
   - Compact `git diff`: only moved code, imports, header lines, the docstring, the registration block, banner removals and the step's listed test edits.
6. **Commit:** `git_commit(paths=[...])` with the files the step lists.

If a check fails and the cause is not one of the edits the issue allows, write one line to `pr_info/.blocked.txt` and stop.

## Registration block after step 4

```python
from tableau_local_mcp.tools import (  # noqa: F401
    actions,
    analysis_visuals,
    calc_fields,
    custom_sql,
    field_dependencies,
    filters,
    hyper,
    parameters,
    sets,
    tooltips,
    worksheets_combo,
    worksheets_create,
    worksheets_manage,
    worksheets_modify,
)
```

## Steps

1. `step_1.md`: `worksheets_create` (create, duplicate) plus the test import update
2. `step_2.md`: `worksheets_modify` (modify, reorder shelves, swap rows/cols, mark type)
3. `step_3.md`: `worksheets_manage` (list, rename, remove, title, size)
4. `step_4.md`: `worksheets_combo` (combo chart)
