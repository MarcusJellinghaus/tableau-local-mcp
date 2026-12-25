# Step 1: `worksheets_create`

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_1.md`. Follow the summary's per-step routine with the symbols, header lines, banners and extra edits below. Code moves unchanged. Produce exactly one commit.

## WHERE

- New: `src/tableau_local_mcp/tools/worksheets_create.py`
- Modified: `src/tableau_local_mcp/server.py`, `tests/test_round_trips.py`

## WHAT

Pass the symbols to `move_symbol` in this order:

```python
symbol_names=[
    "CreateWorksheetInput",
    "tableau_create_worksheet",
    "DuplicateWorksheetInput",
    "tableau_duplicate_worksheet",
]
```

Signatures stay unchanged:

- `async def tableau_create_worksheet(params: CreateWorksheetInput) -> str`
- `async def tableau_duplicate_worksheet(params: DuplicateWorksheetInput) -> str`

## HOW

- Header lines, then the docstring:
  ```python
  # mypy: ignore-errors
  # ruff: noqa: ANN001, ANN202, B007, D101, D102, D103, DOC201, F541, UP006, UP035
  # pylint: disable=f-string-without-interpolation
  """MCP tools that create and duplicate worksheets."""
  ```
- Registration block in `server.py`: restore it and add `worksheets_create`.
- Banners to remove from `server.py`:
  - `# --- Tool: Create Worksheet ---`
  - `# Tool #40: Duplicate Worksheet` (the three-line `# ===` banner)
- `import copy` in `server.py` becomes unused. `move_symbol` should drop it; confirm that it did. `import uuid` stays.
- The local `import copy` and `import uuid` inside `tableau_duplicate_worksheet` move unchanged.
- `tableau_create_worksheet` moves whole.

## ALGORITHM

None. This is a pure move.

## DATA

No change. Both tools return `str`, and the input schemas are unchanged.

## TESTS

- Change `tests/test_round_trips.py`, in the same commit as the move:
  - The three uses of `tableau_create_worksheet` and of `CreateWorksheetInput` now come from `worksheets_create`, e.g. `worksheets_create.tableau_create_worksheet`, with `worksheets_create` added to `from tableau_local_mcp.tools import parameters, sets`.
  - No import alias. `from tableau_local_mcp import server` stays, because other cases use it.
  - Keep `move_symbol`'s rewrite if it already does this; otherwise edit by hand.
- No new tests (pure move). `tableau_duplicate_worksheet` is covered only by the snapshot and the compact diff.
- Slow or integration tests: none.

## Commit

Paths: `src/tableau_local_mcp/tools/worksheets_create.py`, `src/tableau_local_mcp/server.py`, `tests/test_round_trips.py`.

Message: `refactor(tools): move worksheet create and duplicate tools to worksheets_create`
