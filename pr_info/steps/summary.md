# Summary: Split 2 — Hyper, visual analysis, parameters, sets, calculated fields (#24)

Part of epic #9 (split `server.py` into modules under 600 lines). Rules:
`.claude/knowledge_base/refactoring_principles.md` and epic #9's decisions.

## Goal

Move five self-contained topics out of `src/tableau_local_mcp/server.py` into a new
`tools` package, one module per topic. Each tool moves together with its input models
and the private helpers only it uses. Code moves unchanged; 80 tools, same behaviour.

## Architectural / design changes

- **New package `src/tableau_local_mcp/tools/`.** It holds the moved tools, one
  module per topic. `server.py` keeps the remaining tools, their models, helpers
  and `main()`.
- **Registration by import.** A tool registers on `app.mcp` only when its module is
  imported. `server.py` imports every tool module once, in one parenthesised block:
  ```python
  from tableau_local_mcp.tools import (  # noqa: F401
      analysis_visuals,
      calc_fields,
      hyper,
      parameters,
      sets,
  )
  ```
  Each step adds its topic. `move_symbol` deletes this block on every run, so each
  step restores it by hand.
- **Import direction:** `server` → `tools.<topic>` → core (`app`, `state`,
  `workbook_io`, `hyper_engine`, `xml_helpers`, `models_common`). Tool modules never
  import `server` or each other. A helper used by more than one topic belongs in core.
- **Hyper tools** use `hyper_engine` (`_get_hyper_process`, `_resolve_hyper_path`)
  and hold no process state of their own.
- **Checker exceptions per module.** Each new module carries epic #9's header lines,
  listing only the codes that fire in it. `server.py`'s header loses codes that go
  stale with the move (`S608`, `SIM117` with hyper; `SIM102` with parameters).
- **Tests** take the moved tools and models from their new modules. Files that count
  or snapshot tools still import `server`.

## Move method (all steps)

1. `move_symbol(..., dry_run=True)`, with each input model listed directly before its
   tool in `symbol_names`. Check the moved bodies are unchanged. Afterwards check
   `git status`: a dry run can leave the destination file behind. If the tool would
   change moved code, move that piece by hand instead (whole top-level statements).
2. Run the real `move_symbol`.
3. Hand edits allowed by the issue:
   - restore the full registration block in `server.py` and add the new topic
   - module docstring and header lines on the new module
   - remove the section banners the move left empty
   - remove the imports in `server.py` the move made unused
   - trim stale codes from `server.py`'s header: re-run ruff, mypy and pylint on
     `server.py` with the candidate codes removed, including those on the
     `# pylint: disable=f-string-without-interpolation,unused-variable` line. Remove
     only the codes that no longer fire.
   - fix the test imports that `move_symbol` wrote, where needed
4. Header lines for a new module: start with none, then run mypy, ruff and pylint on
   it. Run pylint the way CI does (`pylint ./src ./tests`). The knowledge base says
   pylint is not a local gate, but every new module still gets the
   `# pylint: disable=` codes that pylint reports. Add exactly the codes reported, in
   this order and only where codes fire:
   ```
   # mypy: ignore-errors
   # ruff: noqa: <codes>
   # pylint: disable=<codes>
   ```
   Delete an unused import that `move_symbol` added; don't suppress it with `F401`.
5. Checks required by the issue before each commit:
   - `run_ruff_check(select=["F401"], extra_args=["--ignore-noqa"], target_directories=["src"])`:
     only `json`, `SqlType` and the registration names may remain in `server.py`.
   - `run_pytest_check(extra_args=["tests/test_tool_snapshot.py"])` on its own
     (the full run can't catch a missing registration, because test files import
     tool modules directly).
   - Full test run: all green, same test count, a fresh import of `server` lists 80 tools.
   - `check_file_size(max_lines=600)` passes for the new modules.
   - Formatter, then commit with explicit `paths`.

## Files created / modified

Created:
- `src/tableau_local_mcp/tools/__init__.py`: one line, `"""MCP tools, one module per topic."""`
- `src/tableau_local_mcp/tools/hyper.py` (~420 lines)
- `src/tableau_local_mcp/tools/analysis_visuals.py` (~540 lines)
- `src/tableau_local_mcp/tools/calc_fields.py` (~250 lines)
- `src/tableau_local_mcp/tools/parameters.py` (~475 lines)
- `src/tableau_local_mcp/tools/sets.py` (~300 lines)

Modified:
- `src/tableau_local_mcp/server.py`: code removed, registration block, imports, header
- `tests/test_server.py`: `tableau_query_hyper`, `HyperQueryInput`,
  `tableau_add_calculated_field`, `AddCalculatedFieldInput`
- `tests/test_round_trips.py`: `tableau_query_hyper`, `tableau_add_parameter`,
  `tableau_add_set` and their input models
- `docs/architecture/architecture.md`: layout and import direction (step 1)

Not touched: README, `.claude/CLAUDE.md` (split 7, #29), `pyproject.toml`,
`.large-files-allowlist`, `tests/tool_snapshot.json`.

## Steps (one commit each)

1. `tools/hyper.py`, plus the `tools` package and the architecture doc
2. `tools/analysis_visuals.py`
3. `tools/calc_fields.py`
4. `tools/parameters.py`
5. `tools/sets.py`, which removes the shared `# --- Tier 1: Parameters & Sets ---` banner

## Decisions

- `tableau_add_table_calculation` is not moved here.
- `_sanitize_field_name` stays in `xml_helpers`, although only `calc_fields` uses it.
- `# Input Models (Pydantic v2)` and `# Tools` banners stay in `server.py`.
- Tests for a pure move: in each step, after the real `move_symbol`, point the tests
  at the new module in the same commit (fixing what `move_symbol` wrote). The
  existing tests and the tool snapshot are the regression guard. No new tests.
