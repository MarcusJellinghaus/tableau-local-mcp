# Step 2: `worksheets_modify`

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_2.md`. Follow the summary's per-step routine with the symbols, header lines, banners and extra edits below. Code moves unchanged. Produce exactly one commit.

## WHERE

- New: `src/tableau_local_mcp/tools/worksheets_modify.py`
- Modified: `src/tableau_local_mcp/server.py`

## WHAT

Pass the symbols to `move_symbol` in this order:

```python
symbol_names=[
    "ModifyWorksheetInput",
    "tableau_modify_worksheet",
    "ReorderShelvesInput",
    "tableau_reorder_shelves",
    "SwapRowsColsInput",
    "tableau_swap_rows_cols",
    "SetMarkTypeInput",
    "tableau_set_mark_type",
]
```

Signatures stay unchanged:

- `async def tableau_modify_worksheet(params: ModifyWorksheetInput) -> str`
- `async def tableau_reorder_shelves(params: ReorderShelvesInput) -> str`
- `async def tableau_swap_rows_cols(params: SwapRowsColsInput) -> str`
- `async def tableau_set_mark_type(params: SetMarkTypeInput) -> str`

## HOW

- Header lines, then the docstring:
  ```python
  # mypy: ignore-errors
  # ruff: noqa: ANN001, ANN202, D101, D103, DOC201, F541, F841, UP006, UP035, UP045
  # pylint: disable=f-string-without-interpolation,unused-variable
  """MCP tools that change a worksheet's shelves and mark type."""
  ```
- Registration block in `server.py`: restore it and add `worksheets_modify`.
- Delete the stray line `from tableau_local_mcp.server import _resolve_field_ref` from `worksheets_modify.py`. `move_symbol` adds it because `tableau_modify_worksheet` has a nested function of that name. Don't suppress it with `F401`. If it stays, importing the server fails with a circular import.
- The nested `_resolve_field_ref` stays inside `tableau_modify_worksheet`, unchanged.
- Banners to remove from `server.py` (each is a three-line `# ===` banner):
  - `# Tool #41: Modify Worksheet (change mark type, add/remove encodings)`
  - `# Tool #62: Reorder Shelves (modify rows/columns field order)`
  - `# Tool #66: Set Mark Type`
  - `# Tool #69: Swap Rows and Columns`
- If, after the stray import is deleted, the new module still imports anything from `tableau_local_mcp.server`, write one line to `pr_info/.blocked.txt` and stop.

## ALGORITHM

None. This is a pure move.

## DATA

No change. All four tools return `str`, and the input schemas are unchanged.

## TESTS

- No test file changes. No test calls these tools; the snapshot and the compact diff are the proof.
- Slow or integration tests: none.

## Commit

Paths: `src/tableau_local_mcp/tools/worksheets_modify.py`, `src/tableau_local_mcp/server.py`.

Message: `refactor(tools): move worksheet shelf and mark tools to worksheets_modify`
