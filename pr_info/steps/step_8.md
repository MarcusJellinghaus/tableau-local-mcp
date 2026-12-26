# Step 8: Move the worksheet collector into `worksheet_view.py`

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_8.md`). Implement
> step 8 only. It is a pure refactor:
> 1. Move `_analyze_worksheet` from `tools/analysis_visuals.py` into the new core module
>    `src/tableau_local_mcp/worksheet_view.py` with the refactoring tool `move_symbol`.
> 2. Add the module's layer to `.importlinter` and its line to
>    `docs/architecture/architecture.md`.
>
> No reply changes: all existing tests must pass unchanged. Finish with all checks passing
> and one commit.

## WHERE

- New: `src/tableau_local_mcp/worksheet_view.py`
- Modified: `src/tableau_local_mcp/tools/analysis_visuals.py` (imports the moved
  function)
- Modified: `.importlinter`: the line `hyper_engine` becomes `hyper_engine |
  worksheet_view`
- Modified: `docs/architecture/architecture.md`:
  - one bullet for `worksheet_view.py`: it reads a worksheet's visual configuration into
    a dict, kept apart from the formatters that later steps add;
  - its imports in the "Imports run one way" paragraph: `worksheet_view` →
    `field_reading`, `field_uses`, `xml_order` and the modules the moved code needs

## WHAT

```python
# worksheet_view.py
def _analyze_worksheet(
    ws: etree._Element, instances: dict[tuple[str, str], tuple[str, str]]
) -> dict[str, Any]: ...   # unchanged
```

## HOW

- `tools/analysis_visuals.py`:
  `from tableau_local_mcp.worksheet_view import _analyze_worksheet`.
- The module docstring of `worksheet_view.py` says what it holds: the reader of a
  worksheet's visual configuration and, from step 9, its formatters.

## ALGORITHM

None (move only).

## DATA

Unchanged.

## TESTS

- No new tests. The existing tests of `tableau_analyze_visuals` must pass unchanged.
- The import-linter contracts must hold with the new layer.

Slow or integration tests: none.
