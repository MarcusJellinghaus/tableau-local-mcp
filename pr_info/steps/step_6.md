# Step 6: dashboard create and rename use the shared name check

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_6.md`):
make `tableau_create_dashboard` and `tableau_rename_dashboard` use `_check_sheet_name`
and write the stripped name everywhere. Tests first. One commit.

## WHERE

- `src/tableau_local_mcp/tools/dashboards.py` — `tableau_create_dashboard`,
  `tableau_rename_dashboard`
- `tests/tools/test_sheet_names.py`, `tests/tools/test_dashboards.py`

## WHAT

`tableau_create_dashboard`:
- Replace the `.//dashboard` exact-name loop with
  `name = _check_sheet_name(root, params.dashboard_name)` (`ValueError` →
  `return f"Error: {e}"`).
- Use `name` for the `<dashboard name>`, the window name, `_add_viewpoint(root, name, …)`
  and the reply.

`tableau_rename_dashboard`:
- `target = _find_dashboard(root, params.old_name)` (unstripped, direct children only);
  `None` → the existing "not found" error.
- Replace the own-kind loop with
  `new_name = _check_sheet_name(root, params.new_name, own=target)`.
- Use `new_name` for `target.set`, the window loop, `_rename_dashboard_refs` and the reply.
  (The window loop's class condition comes in step 7.)

In both tools, as in step 3, `except ValueError as e: return f"Error: {e}"` must wrap
the `_check_sheet_name` call directly:
```python
try:
    name = _check_sheet_name(root, params.dashboard_name)  # rename: params.new_name, own=target
except ValueError as e:
    return f"Error: {e}"
```
Otherwise the tools' generic `except Exception` replies
`Error: ValueError: A ... already exists.` instead of the required text.

## HOW

Import `_check_sheet_name` from `tableau_local_mcp.xml_helpers` (the module already
imports from it) and `_find_dashboard` from `tableau_local_mcp.dashboard_xml`. No change
to tool descriptions or models; `dashboards.py` must stay within the file size limit.

## ALGORITHM

```
root = tree.getroot()
name = _check_sheet_name(root, params.dashboard_name)        # create
target = _find_dashboard(root, params.old_name)               # rename
new_name = _check_sheet_name(root, params.new_name, own=target)
```

## DATA

Errors: `Error: A worksheet named 'Sheet 1' already exists.` (dashboard named like a
worksheet), `Error: A dashboard named 'B' already exists.`,
`Error: A story named 'Story 1' already exists.`, `Error: A name can't be blank.`

## TESTS

- `tests/tools/test_dashboards.py`: `test_name_of_other_dashboard_is_refused` expects
  `"Error: A dashboard named 'B' already exists."`.
- `tests/tools/test_sheet_names.py`, parametrized over create and rename (rename "Dash"):
  - `"sheet 2"` → worksheet error; `"STORY 1"` → story error
  - create: `"dash"` → `A dashboard named 'Dash' already exists.` (dashboard against
    dashboard in another case)
  - `" New "` → dashboard, its window (class `dashboard`) and the reply use "New"
  - `""` and `"   "` → `Error: A name can't be blank.` (rename's model accepts an empty
    string; create's model refuses `""` — accept `ValidationError` there)
  - rename "Dash" → "DASH" succeeds (own name in another case)
  - the cached workbook is unchanged after each refusal

Slow or integration tests: `tests/schema_cases/test_schema_cases.py` (dashboard cases),
`tests/test_name_lookups.py` must still pass.
