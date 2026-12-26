# Step 2: `tableau_list_worksheets` marks hidden sheets

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_2.md`) of issue
#115. Step 1 is done. Write the tests first, then change the code until they pass. Run the
project's checks. Make one commit for this step.

## WHERE

- `src/tableau_local_mcp/worksheet_xml.py`
- `src/tableau_local_mcp/tools/worksheets_manage.py`
- `README.md`
- `tests/tools/test_worksheets_manage.py`
- `tests/tools/test_worksheets_create.py`

## WHAT

- `worksheet_xml.py`: new helper, placed after `_worksheet_window`:

  ```python
  def _is_hidden(win: etree._Element) -> bool:
      """Whether a <window> is hidden: the schema's boolean, so "true" or "1"."""
      return win.get("hidden") in ("true", "1")
  ```

- `worksheets_manage.py`, `tableau_list_worksheets`: for each worksheet, write `hidden, ` before
  `mark:` when its window is hidden. Visible sheets and sheets without a window keep the line
  they have today.
- Tool description: `"List all worksheets in a workbook with basic info (name, hidden, mark type, datasource)."`
  Keep it this short.
- `README.md`: the `tableau_list_worksheets` line gets the same wording.

## HOW

- Import `_is_hidden` from `tableau_local_mcp.worksheet_xml` next to the existing imports.
- Find windows as `_worksheet_window` does: `root.findall("./windows/window[@class='worksheet']")`,
  matched by `get("name")`, never by an XPath name literal (apostrophes, #98).

## ALGORITHM

```
hidden = {w.get("name") for w in root.findall("./windows/window[@class='worksheet']") if _is_hidden(w)}
for ws in worksheets:
    ... mark, ds_name as today ...
    state = "hidden, " if name in hidden else ""
    lines.append(f"- **{name}** ({state}mark: {mark}, ds: {ds_name})")
```

## DATA

The list line becomes `- **New** (hidden, mark: Automatic, ds: federated.sales)` for a hidden
sheet. Other lines are unchanged.

## TESTS

Write first:

- `tests/tools/test_worksheets_manage.py`
  - Use a workbook with a window `hidden='1'` (e.g. `BASE_TWB` with `Sheet 2`'s
    `hidden='true'` replaced by `hidden='1'` and `Sheet 1`'s `hidden='true'` removed). That
    sheet is listed with `(hidden, mark:`, and the visible one with `(mark:`.
  - A window with `hidden='false'` is not marked.
- `tests/tools/test_worksheets_create.py`: a sheet created with `hidden=true` is listed as
  hidden. A sheet created without `hidden` is not. Likewise, a sheet duplicated with
  `hidden=true` is listed as hidden, and one duplicated without `hidden` is not.

Slow or integration tests: `tests/test_mcp_client.py` (tool list size).
