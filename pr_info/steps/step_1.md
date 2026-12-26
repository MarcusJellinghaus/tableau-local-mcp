# Step 1: sheets are visible by default

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_1.md`) of issue
#115. Write the tests first, then change the code until they pass. Run the project's checks.
Make one commit for this step.

## WHERE

- `src/tableau_local_mcp/worksheet_xml.py`
- `src/tableau_local_mcp/tools/worksheets_create.py`
- `tests/test_worksheet_xml.py`
- `tests/schema_cases/cases_worksheets.py`
- `tests/tools/test_worksheets_create.py`
- `tests/tools/test_worksheets_manage.py`
- `tests/tool_snapshot.json`

## WHAT

- `worksheet_xml.py`: `_worksheet_window(root: etree._Element, name: str, hidden: bool = False) -> etree._Element`.
  Only the default changes. Update the docstring: a new window is visible unless `hidden`.
- `worksheets_create.py`:
  - `CreateWorksheetInput.hidden: bool = Field(False, description=...)`
  - `DuplicateWorksheetInput.hidden: bool = Field(default=False, description=...)`
  - A short description for both, e.g. `"True: no tab of its own, e.g. for a sheet shown only on a dashboard"`.
    Drop "Default True." from the create description.
  - The replies of both tools get one line, only when `params.hidden` is true:
    `"**Hidden:** the sheet has no tab of its own.\n"`. Place it before the "**Important:**" line.
- `tableau_create_combo_chart` and the duplicate code that copies a source window stay as they are.
  The duplicate code already deletes `hidden` when `params.hidden` is false.

## HOW

- No new imports. Callers of `_worksheet_window` without `hidden` (size, title, legend,
  `_hide_title`, `_show_title`) now get a visible window.
- Regenerate `tests/tool_snapshot.json` with `UPDATE_TOOL_SNAPSHOT=1` (see
  `tests/test_tool_snapshot.py`), then rerun without it. The diff must show only the two
  `"default": true` → `false` changes, for `tableau_create_worksheet` and
  `tableau_duplicate_worksheet`. `tableau_hide_field` keeps `true`.

## ALGORITHM

```
reply = existing reply text up to the blank line before **Important:**
if params.hidden:
    reply += "**Hidden:** the sheet has no tab of its own.\n"
reply += "\n**Important:** ..."
```

## DATA

Reply strings only. No change to return types.

## TESTS

Write or change first:

- `tests/test_worksheet_xml.py`
  - `test_worksheet_window_creates_full_window`: assert `win.get("hidden") is None`; fix the
    docstring ("visible by default").
  - Turn `test_worksheet_window_visible_and_creates_windows` into a `hidden=True` test: the
    attribute is `"true"`, and a missing `<windows>` is created.
- `tests/schema_cases/cases_worksheets.py`, case `duplicate_worksheet`: replace
  `[@hidden='true']` with `[not(@hidden)]`. The source `Sheet 1` is hidden in `BASE_TWB`, so this
  covers "hidden source gives a visible copy". Leave the hidden windows in `BASE_TWB` unchanged.
- `tests/tools/test_worksheets_create.py`
  - create without `hidden`: the new window has no `hidden` attribute, and the reply has no "Hidden".
  - create with `hidden=true`: `hidden='true'`, and the reply contains "**Hidden:**".
  - duplicate of a hidden source without `hidden`: no attribute. Use `write_twb(BASE_TWB)`
    (from `schema_cases.schema_case`) and source `Sheet 1`.
  - duplicate with `hidden=true`: `hidden='true'`, and the reply contains "**Hidden:**".
  - Find windows by `class='worksheet'` and `get("name")`. Don't assert on `maximized` (#93).
- `tests/tools/test_worksheets_manage.py`: `tableau_set_worksheet_size` (`fit="entire-view"`) and
  `tableau_set_worksheet_title` on a sheet without a window each create a window without `hidden`.
  Use `BASE_TWB` with the `Sheet 2` window cut out, as `_no_sheet_2_window` in
  `cases_worksheets.py` does.
- Fix any other existing test that asserts the old default; none besides the two above are known.

Slow or integration tests: `tests/schema_cases/test_schema_cases.py` (schema check of every
case), `tests/test_tool_snapshot.py`, `tests/test_mcp_client.py` (tool list size).
