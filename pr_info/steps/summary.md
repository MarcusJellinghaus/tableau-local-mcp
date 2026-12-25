# Summary: Split 6 — dashboards (#28)

Part of epic #9 (split `server.py` into modules under 600 lines). Rules: `.claude/knowledge_base/refactoring_principles.md` and the **Decisions** section of epic #9.

## Goal

Move 13 dashboard and action tools (~1,400 lines), each with its input model, out of `src/tableau_local_mcp/server.py`:

- 2 into the existing `tools/actions.py`
- 5 into a new `tools/dashboards.py`
- 6 into a new `tools/dashboard_layout.py`

The code moves unchanged. Behaviour, tool names, input schemas and the tool snapshot stay the same: still 80 tools.

## Architectural / design changes

- **More topic modules.** Dashboard tools now live in two topic modules under `tools/`:
  - `dashboards.py`: dashboard lifecycle (create, modify, rename, remove, list)
  - `dashboard_layout.py`: zones and layout (objects, quick filters, containers, positions, device size, layout tree)
- **`tools/actions.py`** now holds all action tools: list (from split 3), add and remove.
- **Registration is unchanged in kind.** A tool registers on the shared `mcp` instance from `app.py` when its module is imported. `server.py` imports every topic in one parenthesised block with `# noqa: F401`; this split adds `dashboard_layout` and `dashboards` to it.
- **Dependency direction stays the same.** Tool modules import only the core (`app`, `state`, `workbook_io`, `xml_helpers`, `models_common`), never `server`. These 13 tools have no private helpers of their own.
- **Checker exceptions move with the code.** Each module carries its own header lines (`# mypy: ignore-errors`, `# ruff: noqa: ...`, `# pylint: disable=...`) that name only the codes that fire in it. After the last step, `ANN001` and `ANN202` no longer fire in `server.py` and come out of its header.
- **`server.py` shrinks** from ~3,800 to ~2,400 lines and keeps the field, group, bin, filter, sort and workbook tools for split 7 (#29).

## Move method (from the issue, shared by all steps)

- Move with `mcp__mcp-tools-py__move_symbol`:
  - `dry_run=True` first; check that the moved bodies are byte-identical.
  - Pass the symbols in the listed order, each model directly before its tool.
  - Move by hand only a piece the tool would change.
- After every move:
  - Paste back the registration block `from tableau_local_mcp.tools import (  # noqa: F401 ...)` in `server.py`, which `move_symbol` damages, and add the new topic. Copy the block before the move.
  - Check `git status` for files a dry run left behind.
- Hand edits allowed:
  - the header lines and one-line docstring of new modules
  - the `# ruff: noqa` line of `actions.py`
  - the registration block
  - deleting `import uuid` from `server.py`
  - removing section banners left empty
  - removing stale codes from `server.py`'s header
- Never import from `server` in a tool module. A plain ruff check shows a stray one as `F811`: delete that import, don't suppress it.
- Checks the issue requires before each commit:
  - the formatter
  - plain `run_ruff_check`: no `F811`, no `F821`
  - `run_ruff_check(select=["F401"], extra_args=["--ignore-noqa"], target_directories=["src"])`: only the registration names may show
  - `run_pytest_check(extra_args=["tests/test_tool_snapshot.py"])` on its own; then the full run, test count unchanged
  - `check_file_size(max_lines=600)`
  - compact diff review: only moves, imports and allowed edits
- One commit per step, three in total, in this order: `actions`, `dashboards`, `dashboard_layout`.

## Files

| File | Change | Step |
|------|--------|------|
| `src/tableau_local_mcp/tools/actions.py` | modified: gains 2 tools, 2 models, `import uuid`, extended `# ruff: noqa` line | 1 |
| `src/tableau_local_mcp/tools/dashboards.py` | **created** | 2 |
| `src/tableau_local_mcp/tools/dashboard_layout.py` | **created** | 3 |
| `src/tableau_local_mcp/server.py` | modified: symbols, banners and `import uuid` removed; registration block extended; header loses `ANN001`, `ANN202` | 1, 2, 3 |
| `tests/test_round_trips.py` | modified: the `dashboard` case uses `dashboards` | 2 |

No new folders. No changes to `docs/`, README, `.claude/CLAUDE.md`, `pyproject.toml` or `.large-files-allowlist`; split 7 (#29) updates the docs.

## Steps

1. `pr_info/steps/step_1.md`: add and remove action tools → `tools/actions.py`
2. `pr_info/steps/step_2.md`: dashboard lifecycle tools → `tools/dashboards.py`
3. `pr_info/steps/step_3.md`: dashboard layout tools → `tools/dashboard_layout.py`
