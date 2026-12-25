# Step 7: Move the sort tools to `tools/sorts.py` and finish the split

## LLM prompt

> Read `pr_info/steps/summary.md` (shared procedure and registration template) and this file,
> `pr_info/steps/step_7.md`. Implement only this step: move the sort tools from
> `src/tableau_local_mcp/server.py` to `src/tableau_local_mcp/tools/sorts.py` with
> `move_symbol`, overwrite `server.py` with the final content below, update the allowlist and the
> stale docs, run the checks and make exactly one commit. Code moves unchanged.

## WHERE

- New: `src/tableau_local_mcp/tools/sorts.py`
- Modified: `src/tableau_local_mcp/server.py`, `.large-files-allowlist`, `README.md`,
  `docs/architecture/architecture.md`, `.claude/CLAUDE.md`

## WHAT

Symbols, in this order:

```
AddSortInput, tableau_add_sort,
RemoveSortInput, tableau_remove_sort
```

Signatures unchanged: `async def tableau_add_sort(params: AddSortInput) -> str`,
`async def tableau_remove_sort(params: RemoveSortInput) -> str`. `main() -> None` stays in
`server.py`.

## HOW

- Header and docstring of `sorts.py`:
  ```python
  # mypy: ignore-errors
  # ruff: noqa: D101, D103, F541, F841, UP006, UP035, UP045
  # pylint: disable=f-string-without-interpolation,unused-variable
  """MCP tools that add and remove worksheet sorts."""
  ```
- After the move, check that `server.py` holds nothing but header, docstring, imports, banners and
  `main()`. If it holds any other code, write one line to `pr_info/.blocked.txt` and stop.
  Otherwise overwrite it with exactly this content (this removes all header lines, the long
  docstring and the banners `Tier 4`, `Tool #37` and `Tool #53` in one write):

  ```python
  """MCP server entry point: registers all tools and runs over stdio."""

  from tableau_local_mcp.app import mcp
  from tableau_local_mcp.tools import (  # noqa: F401
      actions,
      analysis_visuals,
      annotations,
      calc_fields,
      custom_sql,
      dashboard_layout,
      dashboards,
      encodings,
      field_dependencies,
      field_organization,
      field_properties,
      filters,
      filters_datasource,
      filters_worksheet,
      formatting,
      groups_bins,
      hyper,
      parameters,
      sets,
      sorts,
      themes,
      tooltips,
      workbook,
      worksheets_combo,
      worksheets_create,
      worksheets_manage,
      worksheets_modify,
  )

  # =============================================================================
  # Main
  # =============================================================================


  def main() -> None:
      """Run the MCP server over stdio."""
      mcp.run(transport="stdio")


  if __name__ == "__main__":
      main()
  ```
- `.large-files-allowlist`: delete the comment `# Legacy module, until it is split into modules.`
  and the line `src/tableau_local_mcp/server.py` (plus the blank line they leave). Keep the
  `tests/tool_snapshot.json` entry.
- Docs (short edits only):
  - `README.md`, "How It Works" diagram: point at the package
    (`src/tableau_local_mcp/` — `server.py` entry point, `tools/` modules) instead of `server.py`
    alone.
  - `README.md`, "Project Structure": replace `server.py  # MCP server with all 80 tools` with
    `server.py` (entry point: registers the tools, runs over stdio), `app.py`, `state.py`,
    `workbook_io.py`, `hyper_engine.py`, `xml_helpers.py`, `models_common.py` (one comment each)
    and `tools/` (80 tools, one module per topic).
  - `docs/architecture/architecture.md`, lines 8–11: all tools live in
    `src/tableau_local_mcp/tools/<topic>.py`, one module per topic with its input models and
    helpers; `server.py` holds only the registration import and `main()`.
  - `.claude/CLAUDE.md`:
    - Line 5: replace with a sentence that `server.py` is the entry point and the tools live in
      `src/tableau_local_mcp/tools/<topic>.py` (drop "over 9,000 lines" and "Never read it whole").
    - Line 83: keep the sentence, reworded from "the legacy module `server.py`" to the modules
      that still carry exception header lines: the core modules (`hyper_engine.py`,
      `models_common.py`, `workbook_io.py`, `xml_helpers.py`) and the modules under `tools/`.
- Final checks from the issue:
  - A fresh import of `tableau_local_mcp.server` lists 80 tools (`tests/test_server.py`).
  - Outside `tests/`, only `src/tableau_local_mcp/__main__.py` imports from `server`, and only
    `main` (one search).
  - File-size check with `max_lines=600` passes without an allowlist entry for the package.

## ALGORITHM

```
dry run move_symbol(4 symbols); verify bodies; check git status
real move_symbol run
add header + docstring to sorts.py
overwrite server.py with the final content
edit allowlist, README, architecture.md, CLAUDE.md
format; checks; commit
```

## DATA

`server.py`: ~45 lines, one import from `app`, one registration import of 27 tool modules,
`main()`. 80 tools registered; snapshot unchanged.

## TESTS

- No test file changes.
- Snapshot test on its own, then the full suite. Slow/integration tests: none.
