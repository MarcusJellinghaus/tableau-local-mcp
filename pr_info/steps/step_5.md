# Step 5: Move the list-tooltips tool to `tools/tooltips.py`; finish split 3

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_5.md`).
Move `ListTooltipsInput`, `_extract_tooltip_text` and `tableau_list_tooltips` from
`src/tableau_local_mcp/server.py` to the new module `src/tableau_local_mcp/tools/tooltips.py`
with `move_symbol`, code unchanged, and remove the now empty `# Tier 1: Read-Only Analysis
Tools` banner. Produce exactly one commit.

## Precondition

Steps 1–4 are committed: `custom_sql.py`, `field_dependencies.py`, `actions.py` and
`filters.py` exist under `src/tableau_local_mcp/tools/`. If not, write one line to
`pr_info/.blocked.txt` and stop.

`run_pytest_check(extra_args=["tests/test_tool_snapshot.py"])` passes before any change. If it
fails, write one line to `pr_info/.blocked.txt` and stop.

## WHERE

- Create `src/tableau_local_mcp/tools/tooltips.py`.
- Modify `src/tableau_local_mcp/server.py`.

## WHAT

Moved unchanged, in this order:
- `class ListTooltipsInput(BaseModel)` with `validate_filepath(cls, v: str) -> str`
- `def _extract_tooltip_text(elem: etree._Element) -> str` (recursive; only caller:
  `tableau_list_tooltips`)
- `async def tableau_list_tooltips(params: ListTooltipsInput) -> str`, decorated
  `@mcp.tool(name="tableau_list_tooltips", ...)`

Not moved: the module-level `_resolve_field_ref` and `tableau_set_tooltip` stay in
`server.py` (split 5, #27).

## HOW

1. `move_symbol(source_file="src/tableau_local_mcp/server.py",
   symbol_names=["ListTooltipsInput", "_extract_tooltip_text", "tableau_list_tooltips"],
   dest_file="src/tableau_local_mcp/tools/tooltips.py", dry_run=True)`. Check that the moved
   bodies are unchanged, including the recursive call in `_extract_tooltip_text`. If the tool
   changes moved code, move that piece by hand. Run `git status` afterwards.
2. Run the same call without `dry_run`.
3. Top of `tooltips.py`:
   ```python
   # mypy: ignore-errors
   # ruff: noqa: D102, DOC201, UP045
   """MCP tools for worksheet tooltips."""
   ```
   Expected imports (written by `move_symbol`, sorted by the formatter): `os`; `Optional` from
   `typing`; `etree` from `lxml`; `BaseModel, ConfigDict, Field, field_validator` from
   `pydantic`; `mcp` from `tableau_local_mcp.app`; `_parse_workbook` from
   `tableau_local_mcp.workbook_io`. Delete any unused import.
4. `server.py`:
   - Restore the final registration import:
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
     )
     ```
   - Remove the empty banner `# --- Tool: List Tooltips ---`.
   - Remove the now empty three-line banner `# Tier 1: Read-Only Analysis Tools` (with its
     `# ====` lines). Keep `# Tier 2: Safe Write Tools`.

## ALGORITHM

None: pure move.

## DATA

Unchanged: `_extract_tooltip_text` returns the concatenated text of an element tree; the tool
returns a Markdown list, a "Worksheet ... not found" message, or `"Error listing tooltips: ..."`.

## Checks before the commit

- Formatter.
- `run_ruff_check(select=["F401"], extra_args=["--ignore-noqa"], target_directories=["src"])`:
  in `server.py` only the registration names may remain.
- `run_pytest_check(extra_args=["tests/test_tool_snapshot.py"])` on its own.
- `check_file_size(max_lines=600)` passes; the five new modules are under 600 lines.
- The project's other checks per its rules; all tests green, test count unchanged.
- Compact diff shows only the move, header lines, docstring, registration import and banners.

If a check fails and fixing it would change moved code, write one line to
`pr_info/.blocked.txt` and stop.

## TESTS

- Tests to write or change: none (no test references the moved symbols).
- Guard: `tests/test_tool_snapshot.py`.
- Slow or integration tests: none.

## Commit

`refactor(tools): move list-tooltips tool to tools/tooltips.py` — paths: the new module and
`server.py`.
