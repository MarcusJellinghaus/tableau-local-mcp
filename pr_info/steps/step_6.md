# Step 6: Dashboards

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_6.md`):
convert `tools/dashboards.py`, `tools/dashboard_layout.py` and `tools/dashboard_tree.py`
following the routine in the summary, and make non-numeric zone values a `ToolFailure`
naming the node. Write the tests first. One commit.

## WHERE

- `src/tableau_local_mcp/tools/dashboards.py`, `dashboard_layout.py`, `dashboard_tree.py`
- `tests/tools/test_dashboards.py`, `test_dashboard_layout.py`, `test_dashboard_bounds.py`,
  `test_dashboard_tree.py`, `test_dashboard_filter.py`, `tests/tools/conftest.py`,
  `tests/conftest.py` (`sheet_workbook` stays), `tests/test_failed_calls.py`,
  `tests/test_tool_failures.py`; new `tests/tools/test_dashboard_failures.py` if a file
  would pass 600 lines

## WHAT

- Routine in all three modules. The narrow `except ValueError` / `(ValueError,
  ToolFailure)` handlers around `_check_zone` and `_check_dashboard_size` (eight tools) go.
- Failures worded differently: `tableau_modify_dashboard` "No changes specified.",
  `tableau_set_dashboard_layout` "No layout changes specified." → raise.
- Normal replies stay: "No dashboards found.", the edge note from `_edge_notes`.
- `dashboard_tree._tree_worksheet` and `_build_zone`: `ValueError` → `ToolFailure`.
- Non-numeric zone values in `_build_zone`:

```python
def _zone_value(node: dict[str, Any], key: str, path: str) -> int:
    """node[key] as int; raises ToolFailure naming f"{path}.{key}" when it isn't a number."""
```

## HOW

`given = {k: _zone_value(node, k, path) for k in "xywh" if k in node}` replaces the
`int(node[k])` comprehension. Accept what `int()` accepts today for numbers (ints, floats,
digit strings); refuse `None`, `bool`, and anything `int()` refuses.

## ALGORITHM

```
value = node[key]
if isinstance(value, bool) or value is None: refuse
try: return int(value)
except (TypeError, ValueError): refuse
refuse = raise ToolFailure(f"{path}.{key} is {value!r}; it must be a number.")
```

## DATA

Range messages unchanged (`layout_tree.children[1].w is 0; it must be 1 to 100000.`).

## TESTS

- `tests/tools/test_dashboard_bounds.py`: whole-reply comparisons `== "Error: …"` →
  `pytest.raises(ToolFailure, match=re.escape("…"))` with the message without `Error: `.
- `tests/tools/test_dashboard_tree.py`: `"abc"` and `None` for `w` → `ToolFailure`
  matching `layout_tree.children[0].w`.
- Explicit tests for "No changes specified." and "No layout changes specified.".
- `tests/tools/conftest.py`: delete `assert not reply.startswith("Error")` in the
  fixtures.
- `tests/test_failed_calls.py`: no change needed (the helper from step 2 accepts the
  raise).
- `tests/test_tool_failures.py`: remove the three modules; add one row each (e.g.
  `tableau_build_layout_tree` with `{"dashboard_name": "Nope", "layout_tree": {}}` →
  `not found`).

Slow or integration tests: none.
