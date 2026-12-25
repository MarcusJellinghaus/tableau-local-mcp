# Step 3: `worksheets_manage`

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_3.md`. Follow the summary's per-step routine with the symbols, header lines, banners and extra edits below. Code moves unchanged. Produce exactly one commit.

## WHERE

- New: `src/tableau_local_mcp/tools/worksheets_manage.py`
- Modified: `src/tableau_local_mcp/server.py`

## WHAT

Pass the symbols to `move_symbol` in this order:

```python
symbol_names=[
    "ListWorksheetsInput",
    "tableau_list_worksheets",
    "RenameWorksheetInput",
    "tableau_rename_worksheet",
    "RemoveWorksheetInput",
    "tableau_remove_worksheet",
    "SetWorksheetTitleInput",
    "tableau_set_worksheet_title",
    "SetWorksheetSizeInput",
    "tableau_set_worksheet_size",
]
```

Signatures stay unchanged:

- `async def tableau_list_worksheets(params: ListWorksheetsInput) -> str`
- `async def tableau_rename_worksheet(params: RenameWorksheetInput) -> str`
- `async def tableau_remove_worksheet(params: RemoveWorksheetInput) -> str`
- `async def tableau_set_worksheet_title(params: SetWorksheetTitleInput) -> str`
- `async def tableau_set_worksheet_size(params: SetWorksheetSizeInput) -> str`

## HOW

- Header lines, then the docstring:
  ```python
  # mypy: ignore-errors
  # ruff: noqa: D101, D102, D103, F841, UP045
  # pylint: disable=unused-variable
  """MCP tools that list, rename, remove, title and size worksheets."""
  ```
- Registration block in `server.py`: restore it and add `worksheets_manage`.
- Banners to remove from `server.py`:
  - `# --- Tool: Rename Worksheet ---`
  - `# Tool #36: Remove Worksheet` (three-line `# ===` banner)
  - `# Tool #55: Set Worksheet Title` (three-line `# ===` banner)
  - `# Tool #70: List Worksheets` (three-line `# ===` banner)
  - `# Tool #75: Set Worksheet Size` (three-line `# ===` banner)
- `# Tier 2: Safe Write Tools` stays. `RenameWorksheetInput` leaves from under it, but other models remain.

## ALGORITHM

None. This is a pure move.

## DATA

No change. All five tools return `str`, and the input schemas are unchanged.

## TESTS

- No test file changes. No test calls these tools; the snapshot and the compact diff are the proof.
- Slow or integration tests: none.

## Commit

Paths: `src/tableau_local_mcp/tools/worksheets_manage.py`, `src/tableau_local_mcp/server.py`.

Message: `refactor(tools): move worksheet management tools to worksheets_manage`
