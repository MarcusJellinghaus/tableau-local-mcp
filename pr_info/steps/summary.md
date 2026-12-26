# Summary: new sheets are visible by default; sheets can be shown and hidden again (#115)

## Problem

`tableau_create_worksheet` and `tableau_duplicate_worksheet` write `hidden='true'` on the
sheet's `<window class='worksheet'>` unless told otherwise. `_worksheet_window` does the same
when it creates a window for a sheet that has none, which affects `tableau_set_worksheet_size`,
`tableau_set_worksheet_title`, `tableau_modify_worksheet` (title) and `tableau_set_legend`.
Tableau shows no tab for a hidden sheet. No reply and no listing says so, and no tool can show
the sheet again.

## Goal

- New, duplicated and newly windowed sheets are visible unless `hidden=true` is given.
- `tableau_list_worksheets` marks hidden sheets: `- **New** (hidden, mark: …, ds: …)`.
- `tableau_modify_worksheet` gets an optional `hidden`: true hides, false shows, left out
  changes nothing. It refuses `hidden=true` when no other visible sheet or dashboard would remain.
- The replies name the state only when it matters:
  - create and duplicate: only when the new sheet is hidden
  - modify: when the call just showed or hid the sheet, plus a note when no dashboard shows a
    sheet that was just hidden

## Architectural / design changes

The changes are small and follow the existing structure. No new module.

- **`worksheet_xml.py`** (shared worksheet helpers)
  - `_worksheet_window(root, name, hidden: bool = False)`: the default flips to visible. Every
    caller that creates a missing window (size, title, legend, `_hide_title`, `_show_title`)
    gets a visible window without changing its own code.
  - New `_is_hidden(win) -> bool`: the one place that reads the attribute. The schema type is
    boolean, so `"true"` and `"1"` mean hidden; anything else, or no attribute, means visible.
    Used by the list tool and the modify tool.
- **`tools/worksheets_create.py`**: both `hidden` fields default to `False`. One extra reply
  line when the new sheet is hidden. The duplicate code already removes the attribute when
  `hidden` is false, so a hidden source gives a visible copy.
- **`tools/worksheets_manage.py`**: `tableau_list_worksheets` reads the worksheet windows,
  matched by `class='worksheet'` and `get("name")` (a dashboard can have the same name, #98;
  names can hold apostrophes), and prefixes `hidden, ` for hidden sheets.
- **`tools/worksheets_modify.py`**: `ModifyWorksheetInput.hidden: bool | None = None`, and a
  private `_other_visible_tab(root, name)`. The refusal check runs before any change, so a
  refused call leaves the workbook as it was.
  - Only windows count as tabs. A worksheet without a window counts as not visible, so the
    check refuses in the doubtful case.
  - Showing deletes the attribute. Hiding sets `hidden='true'`. A sheet without a window gets
    one in the requested state (through `_worksheet_window(..., hidden=params.hidden)`).
  - `maximized` is never touched.
- Out of scope: `tableau_create_combo_chart` (already visible), `tableau_read_workbook_structure`
  and `tableau_analyze_visuals` (#104), and removing a dashboard whose sheets are hidden.

## Files created or modified

| File | Change | Step |
|---|---|---|
| `src/tableau_local_mcp/worksheet_xml.py` | default `hidden=False`; new `_is_hidden` | 1, 2 |
| `src/tableau_local_mcp/tools/worksheets_create.py` | defaults `False`, descriptions, reply line | 1 |
| `src/tableau_local_mcp/tools/worksheets_manage.py` | list marks hidden sheets, description | 2 |
| `src/tableau_local_mcp/tools/worksheets_modify.py` | `hidden` input, `_other_visible_tab`, refusal, replies | 3 |
| `README.md` | line of `tableau_list_worksheets` | 2 |
| `tests/tool_snapshot.json` | two defaults; new `hidden` input of modify | 1, 3 |
| `tests/test_worksheet_xml.py` | window tests follow the new default | 1 |
| `tests/schema_cases/cases_worksheets.py` | `duplicate_worksheet` expects no `hidden`; cases for hide and show | 1, 3 |
| `tests/tools/test_worksheets_create.py` | defaults, `hidden=true`, hidden source | 1, 2 |
| `tests/tools/test_worksheets_manage.py` | size and title on a sheet without a window; list | 1, 2 |
| `tests/tools/test_worksheets_modify.py` | hide, show, refusal, sheet without a window | 3 |
| `tests/LLM_TEST_PLAN.md` | case WS-11 (show a hidden sheet); coverage table | 4 |
| `tests/llm_test_setups.py` | setup for WS-11: Sheet 1 hidden | 4 |

No files are created except these plan files.

## Steps

1. Visible by default: create, duplicate, and every window `_worksheet_window` creates.
2. `tableau_list_worksheets` marks hidden sheets (`_is_hidden`).
3. `tableau_modify_worksheet` shows and hides a sheet, and refuses to hide the last visible tab.
4. LLM test case WS-11: show a hidden sheet again.
