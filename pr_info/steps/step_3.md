# Step 3: worksheet or dashboard not found (group a)

## LLM prompt

> Implement step 3 of issue #268. Read `pr_info/steps/summary.md` and `pr_info/steps/step_3.md`.
> Write the tests first, then replace the private search code with the helpers of
> `sheet_lookup.py`. Finish with the project's checks passing.

## WHERE

| File | Change |
|---|---|
| `worksheet_xml.py` | delete `_find_worksheet` |
| `tools/encodings.py`, `tools/color_palette.py` | use `_worksheet_named` |
| `tools/sorts.py` | delete `_find_worksheet`, use `_worksheet_named` |
| `tools/formatting.py` | `_find_worksheet` keeps its table check, finds the sheet with `_worksheet_named` |
| `tools/annotations.py` | replace the five search loops |
| `dashboard_build.py` | `_tree_worksheet` delegates to `_worksheet_named` |
| `tools/dashboard_tree.py` | `_dashboard_named`; delete `_find_dashboard` in `dashboard_xml.py` |
| `tools/dashboards.py`, `remove_dashboard` | `_dashboard_named` instead of the loop and of the "No dashboards section" check |
| `tools/themes.py` | `_dashboard_named`; `_named` for each of `worksheet_names` |

Finders that already list the names (`filters_worksheet`, `filters`, `tooltips`,
`worksheets_create`, `worksheets_manage`, `create_dashboard`) stay as they are.

## WHAT / HOW

Signatures in `sheet_lookup.py` are unchanged:
`_worksheet_named(root, name)`, `_dashboard_named(root, name)`, `_named(elements, name)`.
`sheet_lookup` is in a low import layer, so all files above may import it.

The helpers also accept another letter case. Directly after the lookup, set the input to the
element's own name, so no later use keeps the typed one:

```python
ws = _worksheet_named(root, params.worksheet_name)
params.worksheet_name = ws.get("name", "")
```

The same with `params.dashboard_name`. In `remove_dashboard` the window, actions, preview image and
reply all depend on this. In `encodings` the legend window and in `color_palette` the comparisons
with other sheet names do too.

## ALGORITHM

```
_tree_worksheet(root, name):   # never look up a missing, empty or non-text name
    if not isinstance(name, str) or not name:
        available = ", ".join(names of ./worksheets/worksheet) or "(none)"
        raise ToolFailure(f"Worksheet '{name}' not found. Available: {available}")
    return _worksheet_named(root, name)

themes, worksheet_names:
    found = {n: _named(sheets, n) for n in params.worksheet_names}   # sheets: ./worksheets/worksheet
    unknown -> "Worksheet(s) not found: a, b. Available: x, y"
    target_ws = the found elements, each once
```

## DATA

The lookups return the `<worksheet>` / `<dashboard>` element. Messages are those of
`sheet_lookup.py`: `Worksheet 'X' not found. Available: …`.

## TESTS

- `tests/test_next_steps.py`: group a, parametrized over the changed tools: the message lists the
  names.
- Same file: a layout node of type `worksheet` without `worksheet_name`
  (`modify_dashboard_layout`) fails and lists the worksheet names.
- Same file: `remove_dashboard` and one worksheet tool (`modify_legend` or `add_sort`) called with
  the name in another letter case change the right elements and reply with the element's name.
- Update existing tests that expect the old messages or that another letter case fails
  (`tests/test_name_lookups.py`, `tests/tools/`).
- Slow or integration tests: none.
