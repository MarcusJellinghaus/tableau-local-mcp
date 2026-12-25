# Step 4: Move the list-filters tool to `tools/filters.py`

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_4.md`).
Move `ListFiltersInput`, `_parse_filter_element` and `tableau_list_filters` from
`src/tableau_local_mcp/server.py` to the new module `src/tableau_local_mcp/tools/filters.py`
with `move_symbol`, code unchanged. Produce exactly one commit.

## Precondition

`run_pytest_check(extra_args=["tests/test_tool_snapshot.py"])` passes before any change. If it
fails, write one line to `pr_info/.blocked.txt` and stop.

## WHERE

- Create `src/tableau_local_mcp/tools/filters.py`.
- Modify `src/tableau_local_mcp/server.py`.

## WHAT

Moved unchanged, in this order:
- `class ListFiltersInput(BaseModel)` with `validate_filepath(cls, v: str) -> str`
- `def _parse_filter_element(filt: etree._Element) -> dict` (only caller: `tableau_list_filters`)
- `async def tableau_list_filters(params: ListFiltersInput) -> str`, decorated
  `@mcp.tool(name="tableau_list_filters", ...)`

The filter write tools stay in `server.py`; split 7 (#29) moves them to modules of their own.

## HOW

1. `move_symbol(source_file="src/tableau_local_mcp/server.py",
   symbol_names=["ListFiltersInput", "_parse_filter_element", "tableau_list_filters"],
   dest_file="src/tableau_local_mcp/tools/filters.py", dry_run=True)`. Check that the moved
   bodies are unchanged. If the tool changes moved code, move that piece by hand. Run
   `git status` afterwards.
2. Run the same call without `dry_run`.
3. Top of `filters.py`:
   ```python
   # mypy: ignore-errors
   # ruff: noqa: D102, DOC201, UP045
   """MCP tool that lists the worksheet and datasource filters of a workbook."""
   ```
   Expected imports (written by `move_symbol`, sorted by the formatter): `os`; `Optional` from
   `typing`; `etree` from `lxml`; `BaseModel, ConfigDict, Field, field_validator` from
   `pydantic`; `mcp` from `tableau_local_mcp.app`; `_parse_workbook` from
   `tableau_local_mcp.workbook_io`. Delete any unused import.
4. `server.py`:
   - Restore the registration import with `filters` added in alphabetical order, keeping
     every topic already present (`analysis_visuals`, `calc_fields`, `hyper`, `parameters`,
     `sets`, plus any topic from earlier steps of this plan).
   - Remove the empty banner `# --- Tool: List Filters (Comprehensive) ---`. Keep `# Tier 1:
     Read-Only Analysis Tools`.

## ALGORITHM

None: pure move.

## DATA

Unchanged: `_parse_filter_element` returns `{"column": str, "class": str, "details": str}`;
the tool returns a Markdown list, a "Worksheet ... not found" message, or
`"Error listing filters: ..."`.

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

`refactor(tools): move list-filters tool to tools/filters.py` — paths: the new module and
`server.py`.
