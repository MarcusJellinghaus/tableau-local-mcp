# Step 1: Move the Custom SQL tool to `tools/custom_sql.py`

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_1.md`).
Move `CustomSqlInput` and `tableau_list_custom_sql` from `src/tableau_local_mcp/server.py`
to the new module `src/tableau_local_mcp/tools/custom_sql.py` with `move_symbol`, code
unchanged. Produce exactly one commit.

## Precondition

`run_pytest_check(extra_args=["tests/test_tool_snapshot.py"])` passes before any change. If it
fails, write one line to `pr_info/.blocked.txt` and stop.

## WHERE

- Create `src/tableau_local_mcp/tools/custom_sql.py`.
- Modify `src/tableau_local_mcp/server.py`.

## WHAT

Moved unchanged, in this order:
- `class CustomSqlInput(BaseModel)` with `validate_filepath(cls, v: str) -> str`
- `async def tableau_list_custom_sql(params: CustomSqlInput) -> str`, decorated `@mcp.tool(name="tableau_list_custom_sql", ...)`

## HOW

1. `move_symbol(source_file="src/tableau_local_mcp/server.py",
   symbol_names=["CustomSqlInput", "tableau_list_custom_sql"],
   dest_file="src/tableau_local_mcp/tools/custom_sql.py", dry_run=True)`. Check that the moved
   bodies are unchanged. If the tool changes moved code, move that piece by hand. Run
   `git status` afterwards.
2. Run the same call without `dry_run`.
3. Top of `custom_sql.py`:
   ```python
   # mypy: ignore-errors
   # ruff: noqa: D102
   """MCP tool that lists the Custom SQL and Initial SQL queries of a workbook."""
   ```
   Expected imports (written by `move_symbol`, sorted by the formatter): `os`; `BaseModel,
   ConfigDict, Field, field_validator` from `pydantic`; `mcp` from `tableau_local_mcp.app`;
   `_parse_workbook` from `tableau_local_mcp.workbook_io`. Delete any unused import.
4. `server.py`: restore the registration import:
   ```python
   from tableau_local_mcp.tools import (  # noqa: F401
       analysis_visuals,
       calc_fields,
       custom_sql,
       hyper,
       parameters,
       sets,
   )
   ```
   Remove the empty banner `# --- Tool: List Custom SQL ---`. Keep `# Tier 1: Read-Only
   Analysis Tools`.

## ALGORITHM

None: pure move.

## DATA

Unchanged: the tool returns a Markdown string, or `"Error listing custom SQL: ..."`.

## Checks before the commit

- Formatter.
- `run_ruff_check(select=["F401"], extra_args=["--ignore-noqa"], target_directories=["src"])`:
  in `server.py` only the registration names may remain.
- `run_pytest_check(extra_args=["tests/test_tool_snapshot.py"])` on its own.
- `check_file_size(max_lines=600)` passes; the new module is under 600 lines.
- The project's other checks per its rules; all tests green, test count unchanged.
- Compact diff shows only the move, header lines, docstring, registration import and banner.

If a check fails and fixing it would change moved code, write one line to
`pr_info/.blocked.txt` and stop.

## TESTS

- Tests to write or change: none (no test references the moved symbols).
- Guard: `tests/test_tool_snapshot.py`.
- Slow or integration tests: none.

## Commit

`refactor(tools): move custom SQL tool to tools/custom_sql.py` — paths: the new module and
`server.py`.
