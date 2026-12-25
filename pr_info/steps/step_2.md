# Step 2: `tools/analysis_visuals.py`

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_2.md`)
> of issue #24. Move the visual analysis tool from `src/tableau_local_mcp/server.py`
> to `src/tableau_local_mcp/tools/analysis_visuals.py` with `move_symbol`, following
> the summary's move method. Run the checks the summary names, and make exactly one commit.

## WHERE

- Create `src/tableau_local_mcp/tools/analysis_visuals.py`
- Modify `src/tableau_local_mcp/server.py`

## WHAT

`symbol_names`, in this order (the model directly before its tool):
```
_analyze_worksheet, _analyze_dashboard, _analyze_actions, _format_visual_analysis,
AnalyzeVisualsInput, tableau_analyze_visuals
```
- `def _analyze_worksheet(ws: etree._Element) -> dict`
- `def _analyze_dashboard(db: etree._Element) -> dict`
- `def _analyze_actions(root: etree._Element) -> list`
- `def _format_visual_analysis(analysis: dict) -> str`
- `async def tableau_analyze_visuals(params: AnalyzeVisualsInput) -> str`

## HOW

- `tools/analysis_visuals.py`: header lines (measured), a one-line module docstring,
  imports from core (`app.mcp`, `workbook_io._parse_workbook`) and third-party
  (`lxml.etree`, `pydantic`). Never import `server`.
- `server.py`:
  - restore the registration block with `analysis_visuals` and `hyper`.
  - remove the empty banner `# Visual Analysis Tool` (with its `# ===` lines).
  - remove only the imports the move made unused (none are expected).
  - trim header codes that no longer fire in `server.py`: re-run ruff, mypy and pylint
    on it with the candidate codes removed (the `# pylint: disable=` line included);
    remove only the codes that no longer fire.
- The module is ~540 lines with little headroom. If `check_file_size(max_lines=600)`
  fails for it, write one line to `pr_info/.blocked.txt` and stop.

## ALGORITHM

```
move_symbol(..., dry_run=True); verify bodies; git status
move_symbol(...)
add docstring + measured header to the new module
restore registration block (analysis_visuals, hyper); remove banner; trim header
run required checks; format; commit
```

## DATA

No data structures change.

## TESTS

- No test references these symbols, so there are no test edits.
- Regression guard: `tests/test_tool_snapshot.py` (run on its own) and the full test run.
- Slow / integration: none.

## Commit

`refactor(tableau_local_mcp): move visual analysis tool to tools/analysis_visuals.py`
