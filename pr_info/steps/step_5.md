# Step 5: `tableau_remove_worksheet` removes only the worksheet's window

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_5.md`):
make `tableau_remove_worksheet` remove the window of class `worksheet` only. Tests first,
in `tests/tools/test_sheet_names.py`. One commit.

## WHERE

- `src/tableau_local_mcp/tools/worksheets_manage.py` — `tableau_remove_worksheet`,
  step "2. Remove window entry"
- `tests/tools/test_sheet_names.py`

## WHAT

The window loop gets the class condition; everything else (worksheet lookup by exact
unstripped name, zones and viewpoints by `name`, `_remove_sheet_refs`) stays.

## HOW

```python
for win in root.findall(".//window"):
    if win.get("class") == "worksheet" and win.get("name") == params.worksheet_name:
        ...remove, append "window entry", break
```

## ALGORITHM

none beyond the condition above.

## DATA

Reply unchanged.

## TESTS

`tests/tools/test_sheet_names.py`:

- `clash_workbook` (both orders): remove worksheet "Sheet 1" → `_windows` holds no
  `("worksheet", "Sheet 1")` and still holds `("dashboard", "Sheet 1")`; the dashboard
  "Sheet 1" still exists.
- A window without a class named like the worksheet is left in place.

Slow or integration tests: `tests/tools/test_action_refs.py` (remove tests) must still
pass.
