# Step 1 – Move `_pick_datasource` to `xml_helpers.py` (refactor, no behaviour change)

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_1.md`)
> exactly. It only makes room in `src/tableau_local_mcp/tools/filters_worksheet.py`
> (596 lines, limit 600) for steps 2 and 3. No behaviour or message changes. One commit.

## WHERE

- `src/tableau_local_mcp/tools/filters_worksheet.py` – remove `_pick_datasource`, import it.
- `src/tableau_local_mcp/xml_helpers.py` – add `_pick_datasource`.
- `docs/architecture/architecture.md` – the `xml_helpers.py` bullet.

## WHAT

```python
# xml_helpers.py (moved verbatim, docstring included)
def _pick_datasource(
    root: etree._Element, datasource_name: str | None
) -> etree._Element: ...
```

## HOW

- Use the refactoring tool `move_symbol` (source `tools/filters_worksheet.py`, symbol
  `_pick_datasource`, destination `src/tableau_local_mcp/xml_helpers.py`), so the import in
  `filters_worksheet.py` is rewritten. `xml_helpers.py` already imports `etree` and
  `ToolFailure`.
- In `filters_worksheet.py` the import joins the existing
  `from tableau_local_mcp.xml_helpers import (...)` block.
- Do **not** merge it with `_find_datasource`: that one matches case-insensitively, treats
  `""` as a name and has other messages.
- Architecture doc: add `_pick_datasource` (a datasource by internal name or caption, or the
  only one when none is given; Parameters doesn't count) to the `xml_helpers.py` bullet.
- Import rules: unchanged (`tools` → `xml_helpers` is already allowed).

## ALGORITHM

None (move only).

## DATA

Unchanged: returns the `<datasource>` element; raises `ToolFailure` as before.

## TESTS

- No new tests; all existing tests pass unchanged (behaviour and messages are identical).
- Test files to change: none.
- Slow / integration tests: none.
