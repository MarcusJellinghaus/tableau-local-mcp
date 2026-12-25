# Step 4: `worksheets_combo`

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_4.md`. Follow the summary's per-step routine with the symbols, header lines, banners and extra edits below. Code moves unchanged. Produce exactly one commit.

## WHERE

- New: `src/tableau_local_mcp/tools/worksheets_combo.py`
- Modified: `src/tableau_local_mcp/server.py`

## WHAT

Pass the symbols to `move_symbol` in this order:

```python
symbol_names=[
    "CreateComboChartInput",
    "tableau_create_combo_chart",
]
```

Signature stays unchanged:

- `async def tableau_create_combo_chart(params: CreateComboChartInput) -> str`

## HOW

- Header lines (no pylint line), then the docstring:
  ```python
  # mypy: ignore-errors
  # ruff: noqa: DOC201, UP006, UP035, UP045
  """MCP tool that creates a dual-axis combo chart worksheet."""
  ```
- Registration block in `server.py`: restore it and add `worksheets_combo`. Afterwards it must match the block in `summary.md` exactly.
- Banner to remove from `server.py`: `# --- Tool: Create Combo Chart ---`.
- `# --- Tier 4: Phase 2 God Mode Write Tools ---` stays. `CreateComboChartInput` leaves from under it, but other models remain.

## ALGORITHM

None. This is a pure move.

## DATA

No change. The tool returns `str`, and the input schema is unchanged.

## TESTS

- No test file changes. No test calls this tool; the snapshot and the compact diff are the proof.
- Slow or integration tests: none.

## Commit

Paths: `src/tableau_local_mcp/tools/worksheets_combo.py`, `src/tableau_local_mcp/server.py`.

Message: `refactor(tools): move combo chart tool to worksheets_combo`
