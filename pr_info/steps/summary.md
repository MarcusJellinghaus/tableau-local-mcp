# Summary — #47: Tools fail with a Python error for nameless worksheets and names with an apostrophe

## Goal

Valid requests work. Wrong ones return the tool's normal "not found" message, not an internal Python error.

## Bugs fixed

1. **Nameless worksheet.** Tableau's XSD makes the worksheet `name` optional, and `.//worksheet` also finds
   the `<worksheet/>` inside a viz extension's settings. The "not found" branch builds its list of
   available names with `ws.get("name")`, which can return `None`. `', '.join(...)` then raises
   `TypeError`. This affects four tools:
   `tableau_duplicate_worksheet`, `tableau_modify_worksheet`, `tableau_remove_worksheet`,
   `tableau_create_dashboard`. The dashboard `name` is required, so dashboards are not affected.
2. **Name with an apostrophe.** `tableau_build_layout_tree` (dashboard name) and `tableau_add_totals`
   (worksheet name) put the name inside a quoted XPath predicate (`[@name='...']`), so they raise
   `SyntaxError: invalid predicate`, also for names that don't exist.

## Design changes

Two small fixes inside tool bodies. No new modules, helpers, models or schema changes.

- **Not-found lists** use `ws.get("name", "?")`, as `tableau_list_worksheets` already does. A
  nameless worksheet is shown as `?`. The four `# type: ignore[arg-type]` comments go, because
  the list is now `list[str]`.
- **`tableau_create_dashboard`** keeps its membership set
  `{ws.get("name") for ws in ...}` unchanged, so `?` never gets into it and a worksheet named
  `?` is not accepted. Only the error branch changes: it builds its list with
  `[ws.get("name", "?") for ws in root.findall(".//worksheet")]`. The list is in workbook order, not set order.
- **Name lookups by `==`.** `tableau_add_totals` and `tableau_build_layout_tree` find the element by
  looping over `.//worksheet` / `.//dashboard` and comparing `el.get("name") == <name>`, as the
  other tools do. No XPath escaping helper is added.

Unchanged: tool names, input models, descriptions, error wording, `tests/tool_snapshot.json`,
`docs/architecture/architecture.md`.

## Out of scope

- `tableau_apply_theme` has the same apostrophe bug (#45 fixes it).
- Lists that show a blank instead of `?` (worksheet filter and action tools).
- Extension `<worksheet/>` elements being listed as `?` worksheets.

## Files

Modified:

- `src/tableau_local_mcp/tools/worksheets_create.py` — `tableau_duplicate_worksheet` (step 1)
- `src/tableau_local_mcp/tools/worksheets_modify.py` — `tableau_modify_worksheet` (step 1)
- `src/tableau_local_mcp/tools/worksheets_manage.py` — `tableau_remove_worksheet` (step 1)
- `src/tableau_local_mcp/tools/dashboards.py` — `tableau_create_dashboard` (step 1)
- `src/tableau_local_mcp/tools/annotations.py` — `tableau_add_totals` (step 2)
- `src/tableau_local_mcp/tools/dashboard_layout.py` — `tableau_build_layout_tree` (step 2)

Created:

- `tests/test_name_lookups.py` — created in step 1, extended in step 2

## Steps

1. [step_1.md](./step_1.md) — not-found message with `?` for nameless worksheets (four tools)
2. [step_2.md](./step_2.md) — name lookups by `==` instead of a quoted XPath (two tools)
