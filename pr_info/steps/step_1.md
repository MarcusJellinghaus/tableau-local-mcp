# Step 1 — Not-found message with `?` for nameless worksheets

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_1.md` exactly: write the test
> first and confirm it fails, then make the four code changes. Change nothing else. One commit.

## WHERE

- `tests/test_name_lookups.py` (new)
- `src/tableau_local_mcp/tools/worksheets_create.py` — `tableau_duplicate_worksheet`
- `src/tableau_local_mcp/tools/worksheets_modify.py` — `tableau_modify_worksheet`
- `src/tableau_local_mcp/tools/worksheets_manage.py` — `tableau_remove_worksheet`
- `src/tableau_local_mcp/tools/dashboards.py` — `tableau_create_dashboard`

## TESTS (write first)

`tests/test_name_lookups.py`:

- Module docstring: tool lookups by name with nameless worksheets and names containing an apostrophe.
- Module constant `WORKBOOK`: the workbook XML. The worksheets come in this order, which the test relies on:

  ```xml
  <?xml version='1.0' encoding='utf-8'?>
  <workbook version='18.1'>
    <datasources>
      <datasource caption='Sales' name='federated.sales'>
        <column caption='Amount' datatype='real' name='[Amount]' role='measure' type='quantitative' />
      </datasource>
    </datasources>
    <worksheets>
      <worksheet name='Sheet 1'><table /></worksheet>
      <worksheet name="O'Brien"><table /></worksheet>
      <worksheet />
    </worksheets>
    <dashboards>
      <dashboard name="Bob's View" />
    </dashboards>
  </workbook>
  ```

- Fixture `workbook_path(tmp_path) -> Path`: writes `WORKBOOK` to `tmp_path / "names.twb"` (UTF-8).
  The autouse cache-clearing fixture in `tests/conftest.py` already applies.
- `test_not_found_lists_nameless_worksheet(workbook_path, tool, model, args, missing)`, parametrized
  over `tool, model, args, missing`:

  | id | tool | model | args | missing |
  |---|---|---|---|---|
  | `duplicate` | `worksheets_create.tableau_duplicate_worksheet` | `DuplicateWorksheetInput` | `{"source_worksheet": "Nope", "new_name": "Copy"}` | `"Nope"` |
  | `modify` | `worksheets_modify.tableau_modify_worksheet` | `ModifyWorksheetInput` | `{"worksheet_name": "Nope"}` | `"Nope"` |
  | `remove` | `worksheets_manage.tableau_remove_worksheet` | `RemoveWorksheetInput` | `{"worksheet_name": "Nope"}` | `"Nope"` |
  | `dashboard` | `dashboards.tableau_create_dashboard` | `CreateDashboardInput` | `{"dashboard_name": "New", "worksheets": [{"worksheet_name": "Nope"}]}` | `"Nope"` |
  | `dashboard-question-mark` | `dashboards.tableau_create_dashboard` | `CreateDashboardInput` | `{"dashboard_name": "New", "worksheets": [{"worksheet_name": "?"}]}` | `"?"` |

  Body:

  ```python
  result = asyncio.run(tool(model(filepath=str(workbook_path), **args)))
  assert result.startswith(f"Error: Worksheet '{missing}' not found.")
  assert "Available: Sheet 1, O'Brien, ?" in result
  ```

  The `dashboard-question-mark` row checks that `?` appears only in the message and is never
  accepted as a worksheet name. The `dashboard` row checks that the list is in workbook order.
- Before the fix, every row fails: the tools return `Error...: TypeError: sequence item ...: ...`.
  This includes the `dashboard-question-mark` row: `"?"` is not in the `{…, None}` set, so it
  reaches the same `', '.join` and fails with the same `TypeError`.

Slow / integration tests exercising this step: none.

## WHAT / HOW

No new functions, imports or signatures. Each change is the "not found" branch inside an existing
tool body.

- `tableau_duplicate_worksheet`, `tableau_modify_worksheet`, `tableau_remove_worksheet`:
  - in the `avail = [...]` comprehension, `ws.get("name")` / `w.get("name")` →
    `ws.get("name", "?")` / `w.get("name", "?")`;
  - delete the trailing `# type: ignore[arg-type]  # a fallback name would change behaviour`.
- `tableau_create_dashboard`:
  - leave `existing_ws = {ws.get("name") for ws in root.findall(".//worksheet")}` and the
    `not in existing_ws` check unchanged;
  - in the error branch only, build `available = [ws.get("name", "?") for ws in root.findall(".//worksheet")]`
    and join `available` instead of `existing_ws`;
  - delete the `# type: ignore[arg-type] ...` comment.

## ALGORITHM (create_dashboard error branch)

```
existing = {ws.get("name") for ws in worksheets}          # unchanged; None never matches a str
for wz in params.worksheets:
    if wz.worksheet_name not in existing:
        available = [ws.get("name", "?") for ws in root.findall(".//worksheet")]
        return f"Error: Worksheet '{wz.worksheet_name}' not found. Available: {', '.join(available)}"
```

## DATA

Return strings keep their current wording. Only the `Available:` list changes: it has `?` for a nameless
worksheet and is in workbook order, e.g.

- `Error: Worksheet 'Nope' not found.\nAvailable: Sheet 1, O'Brien, ?` (three worksheet tools)
- `Error: Worksheet 'Nope' not found. Available: Sheet 1, O'Brien, ?` (`tableau_create_dashboard`)
