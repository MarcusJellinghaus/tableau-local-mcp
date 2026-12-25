# Step 1: Move encoding tools to `tools/encodings.py`

## LLM prompt

> Read `pr_info/steps/summary.md` (especially "Move procedure") and this file, `pr_info/steps/step_1.md`. Implement step 1 only: move the encoding tools from `src/tableau_local_mcp/server.py` to the new `src/tableau_local_mcp/tools/encodings.py` with `move_symbol` (dry run first), apply the hand edits listed here, update `tests/test_round_trips.py`, run the checks from the summary, and make exactly one commit. Code moves unchanged.

## Precondition

Each symbol under WHAT exists at module level in `server.py`. If one doesn't, write one line to `pr_info/.blocked.txt` and stop.

## WHERE

- Create `src/tableau_local_mcp/tools/encodings.py` (~445 lines).
- Modify `src/tableau_local_mcp/server.py` and `tests/test_round_trips.py`.

## WHAT

`symbol_names`, in this order:

```
AddEncodingInput, tableau_add_encoding,
RemoveEncodingInput, tableau_remove_encoding,
SetColorPaletteInput, tableau_set_color_palette,
SetLegendInput, tableau_set_legend
```

Signatures stay as they are, e.g. `async def tableau_add_encoding(params: AddEncodingInput) -> str`.

## HOW

- Header of `encodings.py`, followed by the module docstring:
  ```python
  # mypy: ignore-errors
  # ruff: noqa: B007, D101, D103, F541, UP006, UP035, UP045
  # pylint: disable=f-string-without-interpolation,unused-variable
  """MCP tools that add and remove worksheet encodings and set color palettes and legends."""
  ```
- Imports come only from the core modules (`app`, `state`, `workbook_io`, `xml_helpers`, `models_common`), never from `server`.
- `server.py`:
  - Restore the registration block and add `encodings` between `custom_sql` and `field_dependencies`.
  - Remove `B007` from the `# ruff: noqa` header line.
  - Remove these banners if nothing is left under them:
    - `# Tool #38: Set Color Palette`
    - `# Tool #42: Add Encoding (Color/Size/Label/Detail/Shape/Tooltip)`
    - `# Tool #43: Remove Encoding`
    - `# Tool #74: Set Legend Visibility`
- `tests/test_round_trips.py`:
  - The `color` case uses `encodings.tableau_set_color_palette` and `encodings.SetColorPaletteInput`.
  - Import with `from tableau_local_mcp.tools import encodings`, merged into the existing `from tableau_local_mcp.tools import ...` line, with no alias. Undo any other import form `move_symbol` writes.

## ALGORITHM

```
dry-run move_symbol -> verify bodies unchanged -> git status clean-up
move_symbol for real
restore registration block (+ encodings); drop B007; drop empty banners
write encodings.py header + docstring
fix test_round_trips.py references
format -> checks from summary -> commit
```

## DATA

No data or return-value changes. Tools still return `str`.

## TESTS

- Change: `tests/test_round_trips.py` (`color` case references only).
- Guard: `tests/test_tool_snapshot.py` run on its own, then the full suite with the test count unchanged.
- Slow/integration tests: none.
