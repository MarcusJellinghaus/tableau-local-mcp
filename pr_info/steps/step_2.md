# Step 2: Move the field dependencies tool to `tools/field_dependencies.py`

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_2.md`).
Move `FieldDependenciesInput` and `tableau_get_field_dependencies` from
`src/tableau_local_mcp/server.py` to the new module
`src/tableau_local_mcp/tools/field_dependencies.py` with `move_symbol`, code unchanged, and
remove `SIM110` from the `server.py` header. Produce exactly one commit.

## Precondition

`run_pytest_check(extra_args=["tests/test_tool_snapshot.py"])` passes before any change. If it
fails, write one line to `pr_info/.blocked.txt` and stop.

## WHERE

- Create `src/tableau_local_mcp/tools/field_dependencies.py`.
- Modify `src/tableau_local_mcp/server.py`.

## WHAT

Moved unchanged, in this order:
- `class FieldDependenciesInput(BaseModel)` with `validate_filepath(cls, v: str) -> str`
- `async def tableau_get_field_dependencies(params: FieldDependenciesInput) -> str`, decorated
  `@mcp.tool(name="tableau_get_field_dependencies", ...)`. Its nested
  `_text_contains_field` moves with it (it is what triggers `SIM110`).

## HOW

1. `move_symbol(source_file="src/tableau_local_mcp/server.py",
   symbol_names=["FieldDependenciesInput", "tableau_get_field_dependencies"],
   dest_file="src/tableau_local_mcp/tools/field_dependencies.py", dry_run=True)`. Check that
   the moved bodies are unchanged. If the tool changes moved code, move that piece by hand.
   Run `git status` afterwards.
2. Run the same call without `dry_run`.
3. Top of `field_dependencies.py`:
   ```python
   # mypy: ignore-errors
   # ruff: noqa: D102, SIM110
   """MCP tool that traces where a field is used across a workbook."""
   ```
   Expected imports (written by `move_symbol`, sorted by the formatter): `os`; `BaseModel,
   ConfigDict, Field, field_validator` from `pydantic`; `mcp` from `tableau_local_mcp.app`;
   `_parse_workbook` from `tableau_local_mcp.workbook_io`. Delete any unused import.
4. `server.py`:
   - Header line `# ruff: noqa: SIM110, UP006, UP035, UP045` becomes
     `# ruff: noqa: UP006, UP035, UP045`.
   - Restore the registration import with `field_dependencies` added in alphabetical order,
     keeping every topic already present (`analysis_visuals`, `calc_fields`, `hyper`,
     `parameters`, `sets`, plus any topic from earlier steps of this plan).
   - Remove the empty banner `# --- Tool: Field Dependencies ---`. Keep `# Tier 1: Read-Only
     Analysis Tools`.

## ALGORITHM

None: pure move.

## DATA

Unchanged: the tool returns a Markdown report, or `"Error tracing dependencies: ..."`.

## Checks before the commit

- Formatter.
- `run_ruff_check(select=["F401"], extra_args=["--ignore-noqa"], target_directories=["src"])`:
  in `server.py` only the registration names may remain.
- `run_pytest_check(extra_args=["tests/test_tool_snapshot.py"])` on its own.
- `check_file_size(max_lines=600)` passes; the new module is under 600 lines.
- The project's other checks per its rules; all tests green, test count unchanged. If ruff
  reports `SIM110` in `server.py`, the code still fires there: put `SIM110` back in the
  header.
- Compact diff shows only the move, header lines, docstring, registration import and banner.

If a check fails and fixing it would change moved code, write one line to
`pr_info/.blocked.txt` and stop.

## TESTS

- Tests to write or change: none (no test references the moved symbols).
- Guard: `tests/test_tool_snapshot.py`.
- Slow or integration tests: none.

## Commit

`refactor(tools): move field dependencies tool to tools/field_dependencies.py` — paths: the
new module and `server.py`.
