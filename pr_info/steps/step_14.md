# Step 14: reference line checks

## LLM prompt

Read `pr_info/steps/summary.md`, then this file. Implement step 14 only: cases and tests first,
then the code, until they and all project checks pass. Make exactly one commit.

## WHERE

- `src/tableau_local_mcp/tools/annotations.py` (`tableau_add_reference_line`)
- Tests: `tests/schema_cases/cases_annotations.py`, `tests/tools/test_annotations.py`

## WHAT

Check before the tree is touched, like the existing `formula` check:

```python
_SCOPES = {"per-table", "per-pane", "per-cell"}
_LABEL_TYPES = {"automatic", "custom", "value", "computation", "none"}
```

- Unknown `scope` → `Error: Unknown scope '…'. Use one of: per-cell, per-pane, per-table.`
- Unknown `label_type` → same form.
- `line_color`, `fill_above`, `fill_below` → `_check_color(value, alpha=True)` (the tool
  documents `#00000000`).

## HOW

- Import `_check_color` from `dashboard_xml`; a `ValueError` becomes `Error: …`.
- The placement of the line in the pane (`_AFTER_REFERENCE_LINES`) is already valid and
  stays.
- Descriptions of `scope`, `label_type` and the colours list the accepted values.

## ALGORITHM

```
for value, allowed, name in ((scope, _SCOPES, "scope"), (label_type, _LABEL_TYPES, "label_type")):
    if value not in allowed: return error
for colour in (line_color, fill_above, fill_below): if colour: _check_color(colour, alpha=True)
```

## DATA

Replies as today.

## TESTS

- Cases: add a reference line with `scope='per-pane'`, `label_type='value'` and colours
  (xpath on `refline` formats); `tableau_remove_reference_line` (setup: add one).
- `test_annotations.py`: `scope='table'`, `label_type='label'`, `line_color='red'` each
  return `Error` and leave the cache unchanged; `fill_above='#00000000'` works.
- Slow / integration tests: none.
