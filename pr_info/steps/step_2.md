# Step 2 — Name lookups by `==` instead of a quoted XPath

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_2.md` exactly: add the test
> first and confirm it fails, then make the two code changes. Change nothing else. One commit.

## Precondition

`tests/test_name_lookups.py` exists from step 1, with `WORKBOOK` containing worksheet `O'Brien`,
dashboard `Bob's View`, and the `workbook_path` fixture. If it does not, write one line to
`pr_info/.blocked.txt` and stop.

## WHERE

- `tests/test_name_lookups.py` (extend)
- `src/tableau_local_mcp/tools/annotations.py` — `tableau_add_totals`
- `src/tableau_local_mcp/tools/dashboard_layout.py` — `tableau_build_layout_tree`

## TESTS (write first)

Add to `tests/test_name_lookups.py`:

- Imports: `annotations`, `dashboard_layout` from `tableau_local_mcp.tools`.
- `test_name_with_apostrophe(workbook_path, tool, model, args, expected)`, parametrized over
  `tool, model, args, expected`:

  | id | tool | model | args | expected (prefix of result) |
  |---|---|---|---|---|
  | `totals` | `annotations.tableau_add_totals` | `AddTotalsInput` | `{"worksheet_name": "O'Brien", "row_totals": True}` | `"Successfully added Grand Totals to 'O'Brien'."` |
  | `totals-unknown` | `annotations.tableau_add_totals` | `AddTotalsInput` | `{"worksheet_name": "Nobody's"}` | `"Error: Worksheet 'Nobody's' not found."` |
  | `layout` | `dashboard_layout.tableau_build_layout_tree` | `BuildLayoutTreeInput` | `{"dashboard_name": "Bob's View", "layout_tree": {"type": "vert", "children": [{"type": "worksheet", "name": "Sheet 1"}]}}` | `"Successfully built layout tree for dashboard 'Bob's View'."` |
  | `layout-unknown` | `dashboard_layout.tableau_build_layout_tree` | `BuildLayoutTreeInput` | `{"dashboard_name": "Nobody's", "layout_tree": {"type": "vert"}}` | `"Error: Dashboard 'Nobody's' not found."` |

  Body:

  ```python
  result = asyncio.run(tool(model(filepath=str(workbook_path), **args)))
  assert result.startswith(expected)
  ```

- Before the fix, every row fails: the tools return `Error ...: SyntaxError: invalid predicate`.

Slow / integration tests exercising this step: none.

## WHAT / HOW

No new functions, imports or signatures. Each change replaces one lookup line inside an existing
tool body. The error branches that follow stay as they are.

- `tableau_add_totals` — replace
  `ws = root.find(f".//worksheet[@name='{params.worksheet_name}']")` with a loop.
- `tableau_build_layout_tree` — replace
  `dash = root.find(f".//dashboard[@name='{params.dashboard_name}']")` with a loop.

Start with a plain `ws = None` / `dash = None` before the loop, as `tableau_modify_worksheet` does; mypy infers the type.

## ALGORITHM

```
ws = None
for w in root.findall(".//worksheet"):
    if w.get("name") == params.worksheet_name:
        ws = w
        break
if ws is None:
    return f"Error: Worksheet '{params.worksheet_name}' not found."   # unchanged
```

The same pattern for `tableau_build_layout_tree`: loop variable `d` over `.//dashboard`, result `dash`, compared with `params.dashboard_name`.

## DATA

Return strings are unchanged. Names with an apostrophe now reach the success path, or the normal
"not found" message.
