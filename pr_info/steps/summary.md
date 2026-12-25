# Summary: Split 5 — encodings and formatting (#27)

Pure move under epic #9. 14 tools, their input models and their private helpers move out of `src/tableau_local_mcp/server.py` into four new tool modules, and `tools/tooltips.py` grows. Code moves byte-identical. 80 tools, behaviour and tool snapshot unchanged.

Rules: issue #27, epic #9, `.claude/knowledge_base/refactoring_principles.md`. Issue #27 is the source of truth for symbol lists, header lines and banners. The steps restate them so each step can be done on its own.

## Architectural / design changes

- **New topic modules** under `src/tableau_local_mcp/tools/`, one per topic. Each holds its tools, their input models and the private helpers only they use:
  - `encodings.py`: add/remove encoding, color palette, legend
  - `formatting.py`: field format, axis, worksheet format
  - `themes.py`: apply theme (its own module, because merging it into another one exceeds 600 lines)
  - `annotations.py`: reference lines, annotations, totals (with `_TABLE_ELEMENT_ORDER` and `_insert_in_table_order`)
  - `tooltips.py` (exists): gains `tableau_set_tooltip` with `_resolve_field_ref` and `_build_tooltip_xml`
- **Registration:** a tool registers when its module is imported (`@mcp.tool` on the shared `app.mcp`). `server.py` imports every topic in one parenthesised `from tableau_local_mcp.tools import (...)  # noqa: F401` block. Each step adds its topic.
- **Dependency direction:** tool modules import the core (`app`, `state`, `workbook_io`, `xml_helpers`, `models_common`), never `server`. Nothing is re-exported from `server.py`.
- **Checker exceptions move with the code:** each module carries its own `# mypy` / `# ruff: noqa` / `# pylint` header lines, listing only codes that fire. Three codes in `server.py`'s header go stale and are removed: `B007` (step 1), `B023` (step 3), `E741` (step 5).
- `server.py` shrinks by roughly 1,900 lines and stays in `.large-files-allowlist`. No other allowlist change.

## Files

Created:
- `src/tableau_local_mcp/tools/encodings.py`
- `src/tableau_local_mcp/tools/formatting.py`
- `src/tableau_local_mcp/tools/themes.py`
- `src/tableau_local_mcp/tools/annotations.py`

Modified:
- `src/tableau_local_mcp/server.py`: symbols removed, empty banners removed, registration block extended, stale header codes removed
- `src/tableau_local_mcp/tools/tooltips.py`: new symbols, extended `# ruff: noqa` line
- `tests/test_round_trips.py`: references follow `tableau_format_field` / `FormatFieldInput` and `tableau_set_color_palette` / `SetColorPaletteInput`

Not modified: `docs/architecture/architecture.md`, README, `.claude/CLAUDE.md` (all updated in split 7, #29), `.large-files-allowlist`.

## Registration block after the last step

```python
from tableau_local_mcp.tools import (  # noqa: F401
    actions,
    analysis_visuals,
    annotations,
    calc_fields,
    custom_sql,
    encodings,
    field_dependencies,
    filters,
    formatting,
    hyper,
    parameters,
    sets,
    themes,
    tooltips,
    worksheets_combo,
    worksheets_create,
    worksheets_manage,
    worksheets_modify,
)
```

## Move procedure (the same for every step)

1. `move_symbol(source_file="src/tableau_local_mcp/server.py", symbol_names=[...], dest_file=..., dry_run=True)`, with symbols in the step's order (each model directly before its tool). Check that the moved class and function bodies are unchanged. Run `git status`: a dry run can leave the destination file behind. Delete it only if it is a new file that did not exist before the step (steps 1–4). In step 5 the destination is the existing tracked `tools/tooltips.py`: if the dry run modified it, stop and report; don't delete or revert it.
2. Run the move for real. Move a piece by hand only if the dry run showed `move_symbol` changing code inside it.
3. Hand edits:
   - Restore the full registration block in `server.py`: `move_symbol` deletes it on every move. Add the step's topic in alphabetical order.
   - Module header: header lines, then a one-line module docstring, in the format of `tools/sets.py`.
   - Remove the step's section banners from `server.py`, but only those with nothing left under them. A banner is either a 3-line `# ===` / `# Tool #NN: …` / `# ===` block or a one-line `# --- Tool: … ---` comment.
   - The step-specific edits.
4. Formatter: it also sorts the unsorted imports that `move_symbol` writes.
5. Checks required by the issue, plus the project's usual checks:
   - `run_ruff_check(select=["F401"], extra_args=["--ignore-noqa"], target_directories=["src"])`: only the registration names may be reported.
   - plain `run_ruff_check`: catches the stray `F811` import and any missing import (`F821`).
   - `run_pytest_check(extra_args=["tests/test_tool_snapshot.py"])` on its own. It imports only `server`, compares all 80 tool names and schemas with the snapshot, and so proves a fresh import of `server` registers 80 tools.
   - full test run, test count unchanged.
   - `check_file_size(max_lines=600)`.
   - compact diff (`git diff` via MCP): only moves, imports and the allowed hand edits.
6. One commit, with explicit `paths`.

TDD does not apply to a pure move: no behaviour changes, and the existing tests (round trips, tool snapshot) are the guard. The only test edits are reference updates in `tests/test_round_trips.py` (steps 1 and 2).

## Steps

1. `encodings.py`
2. `formatting.py`
3. `themes.py`
4. `annotations.py`
5. extend `tooltips.py`
