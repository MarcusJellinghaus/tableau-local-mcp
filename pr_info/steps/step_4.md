# Step 4: Clean up `analysis_visuals.py`

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_4.md`).
> Remove the exception header from `src/tableau_local_mcp/tools/analysis_visuals.py`
> and fix its findings as described below, without changing behaviour or client-visible
> text. Keep the new docstrings short: the module must stay under 600 lines. Verify
> with the scratch probe from step 1 (run with `PYTHONHASHSEED=0`), run the formatter,
> and make exactly one commit containing only `analysis_visuals.py`.

## Precondition

- `.scratch/probe_31/baseline.txt` and `.scratch/test_probe_31.py` exist. If not, write
  one line to `pr_info/.blocked.txt` and stop.

## WHERE

`src/tableau_local_mcp/tools/analysis_visuals.py`

## WHAT

- Delete the three header lines.
- `from typing import Any` (replaces `Optional`); `from mcp.types import ToolAnnotations`.
- 1 decorator → `ToolAnnotations(...)`, same values.
- `Optional[str]` → `str | None` (2×).
- Signatures:

```python
def _analyze_worksheet(ws: etree._Element) -> dict[str, Any]: ...
def _analyze_dashboard(db: etree._Element) -> dict[str, Any]: ...
def _analyze_actions(root: etree._Element) -> list[dict[str, Any]]: ...
def _format_visual_analysis(analysis: dict[str, Any]) -> str: ...
```

- Local annotations `info`, `encodings`, `f_info`, `z_info`, `a_info`, `analysis`:
  `dict` → `dict[str, Any]`.
- Each of the four helpers gets a one-line `Returns:` section (DOC201), e.g.
  `Returns:\n    The worksheet's visual configuration.`
- `validate_filepath` docstring: summary line, `Returns:`, `Raises:` (as step 1).
- F541: `f"\n**Sorts:**"` → plain string.
- Don't sort `mark_type`; its set order is behaviour.
- Fix anything else that fires once the header is gone (fix, don't suppress).

## ALGORITHM

None (mechanical edits).

## DATA

Unchanged: the analysis dict contents and the Markdown output.

## TESTS

- Test files to write or change: none (scratch probe only).
- Tests exercising this step: `tests/test_tool_snapshot.py` (no test calls the tool;
  the probe covers it).
- Probe passes against the baseline, with `PYTHONHASHSEED=0`.
