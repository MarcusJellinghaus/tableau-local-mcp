# Step 6 — `tableau_rename_dashboard` rejects a name already taken

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_6.md`) only.
Write the tests first and confirm they fail, then implement until they pass and the project's checks
are clean. Produce exactly one commit.

## WHERE

- `src/tableau_local_mcp/tools/dashboards.py`: `tableau_rename_dashboard`
- `tests/tools/test_dashboards.py` (new)

## WHAT

No new functions.

## ALGORITHM

```
target = first dashboard with get("name") == old_name -> "Error: Dashboard 'X' not found." if None
for db in root.findall(".//dashboard"):
    if db is not target and db.get("name", "").lower() == new_name.lower():
        return f"Error: A dashboard named '{new_name}' already exists."
rename target, windows and actions as now
```

Same pattern as `tableau_rename_worksheet`. Renaming to the same name (or a case variant of it) stays
allowed, because the target itself is skipped.

## DATA

Success reply unchanged. Error: `Error: A dashboard named '…' already exists.`, tree unchanged.

## TESTS

`tests/tools/test_dashboards.py`, with `sheet_workbook` and two dashboards from `tableau_create_dashboard`:

- rename `A` to `b` while `B` exists → the error above, both names unchanged
- rename `A` to `A` → success

Slow/integration tests: none.
