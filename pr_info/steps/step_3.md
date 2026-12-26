# Step 3: `tableau_modify_worksheet` shows and hides a sheet

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_3.md`) of issue
#115. Steps 1 and 2 are done. Write the tests first, then change the code until they pass. Run
the project's checks. Make one commit for this step.

## WHERE

- `src/tableau_local_mcp/tools/worksheets_modify.py`
- `tests/tools/test_worksheets_modify.py`
- `tests/schema_cases/cases_worksheets.py`
- `tests/tool_snapshot.json`

## WHAT

- `ModifyWorksheetInput.hidden: bool | None = Field(default=None, description="True hides the sheet's tab, false shows it")`.
- Private helper in `worksheets_modify.py`:

  ```python
  def _other_visible_tab(root: etree._Element, name: str) -> bool:
      """Whether a window other than the worksheet window of ``name`` is visible.

      Dashboards and other sheets count; a sheet without a window doesn't.
      """
  ```

- Tool description: add "show or hide it" to the list of changes, e.g.
  `"Modify an existing worksheet: change mark type, update title, add fields to Rows/Columns shelves, clear shelves, or show or hide it."`
- "No changes specified" text: `"No changes specified. Provide mark_type, title, add_rows, add_cols, clear_rows, clear_cols, or hidden."`

## HOW

- Import `_is_hidden` and `_worksheet_window` from `tableau_local_mcp.worksheet_xml`.
- The refusal check goes right after the table check, before step "1. Change mark type", so a
  refused call changes nothing.
- The show/hide change goes after the shelf changes, as step "4".
- Regenerate `tests/tool_snapshot.json` with `UPDATE_TOOL_SNAPSHOT=1`, then rerun without it.
  The diff must show only the new `hidden` property of `ModifyWorksheetInput`.

## ALGORITHM

```
# _other_visible_tab
return any(not _is_hidden(w) for w in root.findall("./windows/window")
           if not (w.get("class") == "worksheet" and w.get("name") == name))

# in tableau_modify_worksheet, before any change
if params.hidden and not _other_visible_tab(root, name):
    return f"Error: Hiding '{name}' would leave no visible sheet or dashboard."

# 4. after the shelf changes
if params.hidden is not None:
    win = _worksheet_window(root, name, hidden=params.hidden)  # a new window gets the state
    if params.hidden: win.set("hidden", "true")
    else: win.attrib.pop("hidden", None)
    changes.append("Hidden" if params.hidden else "Shown")
    # only the sheet's view zone counts: filter and legend zones carry its name too
    if params.hidden and not any(
        z.get("name") == name and z.get("type-v2") is None for z in root.iter("zone")
    ):
        changes.append("Note: no dashboard shows this sheet, so it is visible nowhere")
```

Hiding a sheet that is already hidden, or showing a visible one, applies the same state again
and reports "Hidden" or "Shown". There is no extra branch for it.

## DATA

The reply keeps its form: "✅ Modified worksheet **…**" plus the change list, e.g.
`- Hidden` / `- Shown` and the optional note line. A refusal is a one-line `Error: ...` string.

## TESTS

Write first:

- `tests/tools/test_worksheets_modify.py`
  - Hide, then show: start from a workbook with two visible sheets (`sheet_workbook` plus a
    second `tableau_create_worksheet`). After hide and show, the XML of the cached workbook
    equals the XML before. After the hide, the window has `hidden='true'` and the reply contains
    "Hidden". After the show, the reply contains "Shown".
  - Refusal: `sheet_workbook` gives one visible sheet and no dashboard. `hidden=true` returns
    an `Error:` reply, and the workbook XML is unchanged. A workbook in which everything is
    already hidden would pass the schema check and `tests/workbook_check.py`, so this test is
    the only guard.
  - Hiding is allowed when a dashboard is visible: in `BASE_TWB` (dashboard `Dash` visible),
    hiding `Sheet 2`, which no dashboard shows, succeeds and the reply has the "no dashboard"
    note. Hiding `Sheet 1` (on `Dash`) has no note.
  - A dashboard that holds only a filter card of the sheet still gives the note: `BASE_TWB`
    with `type-v2='filter'` added to the `Sheet 1` zone of `Dash` (and a `param` naming a
    field, as a filter zone has); hiding `Sheet 1` succeeds and the reply has the
    "no dashboard" note.
  - A sheet without a window: `BASE_TWB` without the `Sheet 2` window, `hidden=false` creates a
    window without `hidden`.
  - Hiding a sheet without a window: `BASE_TWB` without the `Sheet 2` window, `hidden=true`
    creates a `class='worksheet'` window for `Sheet 2` with `hidden='true'`. Dashboard `Dash`
    stays visible, so the call is not refused.
  - No arguments: the "No changes specified" reply mentions `hidden`.
- `tests/schema_cases/cases_worksheets.py`, two new cases on `BASE_TWB`:
  - `modify_worksheet-show`: `{"worksheet_name": "Sheet 2", "hidden": False}`, xpath
    `/workbook/windows/window[@class='worksheet'][@name='Sheet 2'][not(@hidden)]`.
  - `modify_worksheet-hide`: setup = the show call above, then
    `{"worksheet_name": "Sheet 2", "hidden": True}`, xpath
    `/workbook/windows/window[@class='worksheet'][@name='Sheet 2'][@hidden='true']`.

Slow or integration tests: `tests/schema_cases/test_schema_cases.py`, `tests/test_tool_snapshot.py`,
`tests/test_mcp_client.py` (tool list size: if the budget is exceeded, shorten the new
descriptions; don't raise `TOOL_LIST_LIMIT`).
