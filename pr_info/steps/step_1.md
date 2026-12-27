# Step 1 — Move the parameter lookup to `xml_helpers.py`

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_1.md`. This is a pure
> move with no change in behaviour. Use the refactoring tool, keep all existing tests
> green, and commit once.

## WHERE

- from `src/tableau_local_mcp/tools/parameters.py`
- to `src/tableau_local_mcp/xml_helpers.py`

## WHAT

Move unchanged:

```python
_NO_PARAMETERS = "No parameters found in this workbook."

def _parameter_column(
    root: etree._Element, param_name: str
) -> tuple[etree._Element, etree._Element]: ...
```

## HOW

- Use `mcp__mcp-tools-py__move_symbol` (source `tools/parameters.py`, symbols
  `_parameter_column` and `_NO_PARAMETERS`, destination `xml_helpers.py`).
- `tools/parameters.py` then imports both from `tableau_local_mcp.xml_helpers`.
  `tableau_list_parameters` still uses `_NO_PARAMETERS`.
- Check that `xml_helpers.py` imports `ToolFailure`.
- `docs/architecture/architecture.md`: add `_parameter_column` (a parameter by caption or
  internal name, ignoring case; the refusal lists the parameters there are) to the
  `xml_helpers.py` entry.

## ALGORITHM

None (move only).

## DATA

Unchanged: `(params_ds, column)`, or `ToolFailure`.

## TESTS

- No new tests. The existing parameter tests (`tests/tools/test_parameter*.py`) cover the
  lookup.
- Slow or integration tests: none.
