# Step 3: The window of a duplicated worksheet is not maximized

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_3.md`) of issue #93.
> Steps 1 and 2 are done. Write the test first, then the code. One commit.

## WHERE

- `src/tableau_local_mcp/tools/worksheets_create.py` — `tableau_duplicate_worksheet`
- Tests: `tests/tools/test_sample_fields.py`

## WHAT

No new function. In `tableau_duplicate_worksheet`, the branch that deep-copies the source window
removes the copy's `maximized` attribute. The `_worksheet_window` branch never sets it.

## ALGORITHM

```
new_win = copy.deepcopy(source_win)
new_win.set("name", name)
new_win.attrib.pop("maximized", None)
... hidden handling and simple-id as today ...
```

## DATA

After duplicating `Sheet 1` of the sample: the source window keeps `maximized='true'`; the copy's
window has no `maximized` attribute; exactly one worksheet window carries `maximized='true'`.

## TESTS

`tests/tools/test_sample_fields.py` (fixture from step 1). Size rule from step 1: if the file gets close
to 600 lines, move the step 2 lookup-only and #95 cases into a second test file first, sharing the
`sample` fixture through `tests/tools/conftest.py` or a shared helper module:
- Precondition: the sample's `Sheet 1` window has `maximized='true'`. If it does not, write one line
  to `pr_info/.blocked.txt` and stop.
- Parametrized over `hidden=True` and `hidden=False`: duplicate `Sheet 1`; assert exactly one window
  with `maximized='true'` (the source's), the copy has no `maximized` attribute, the copy's `hidden`
  matches the parameter, and the workbook is schema valid. The schema accepts two maximized windows,
  so the count is asserted explicitly.

Slow / integration tests: none.
