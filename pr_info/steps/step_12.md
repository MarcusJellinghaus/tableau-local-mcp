# Step 12: `tableau_list_worksheets`: one line per sheet

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_12.md`). Implement
> step 12 only:
> 1. Write the tests.
> 2. Rewrite `tableau_list_worksheets`:
>    - read the direct worksheets only;
>    - one plain line per sheet, keeping "hidden" and showing the datasource caption;
>    - the stopping point without a hint.
> 3. Update the old Markdown tests, the `description=` text, `README.md`, and add a row to
>    `tests/tools/test_reply_sizes.py`.
>
> Finish with all checks passing and one commit.

## WHERE

- Modified: `src/tableau_local_mcp/tools/worksheets_manage.py` (545 lines; must stay below
  600)
- New: `tests/tools/test_sheet_lists_compact.py` (steps 13 and 14 add to it)
- Modified: `tests/tools/test_worksheets_manage.py` and other tests asserting
  `**Worksheets (`; `tests/tools/test_reply_sizes.py`; `README.md`

## WHAT

```python
def _sheet_line(root, ws, hidden: set[str], labels: dict[str, str]) -> str: ...
```
`labels` maps a datasource's internal name to its caption (`_ds_label`), or to
`caption (internal name)` when two top-level datasources share the caption.

## HOW

- The sheet's datasource is `field_uses._sheet_datasource(root, ws)` (skips Parameters).
- `_fit` comes from `reply_stop`.

## ALGORITHM

```
sheets = root.findall("./worksheets/worksheet"); none -> "No worksheets found."
hidden = names of hidden worksheet windows (unchanged)
labels = caption per top datasource, internal name added where captions repeat
return _fit([_sheet_line(...) for sheets], head=f"{len(sheets)} worksheets")
```

## DATA

`Sheet 1: Bar, Sales`; `Sheet 2: hidden, Automatic, Sales`; a sheet without a mark or a
datasource leaves that part out.

## TESTS

`tests/tools/test_sheet_lists_compact.py`:
- every sheet is named; hidden is kept; the datasource caption is shown;
- equal captions show the internal names;
- a story's nested copies are not listed;
- above the stopping point (many sheets): `N of M shown` with no hint.

Add the `tableau_list_worksheets` row to `tests/tools/test_reply_sizes.py`.

Slow or integration tests: none.
