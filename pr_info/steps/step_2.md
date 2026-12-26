# Step 2: `check_workbook` finds wrong windows and names that differ only in case

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_2.md`):
extend `_name_problems` in `tests/workbook_check.py`, tests first. The checker shares no
code with `src/` — keep it that way. One commit.

## WHERE

- `tests/workbook_check.py` — `_name_problems`
- `tests/test_workbook_check.py` — new damage cases

## WHAT

`_name_problems(root: etree._Element) -> list[str]` (signature unchanged) now reports:

- names of worksheets and dashboards that are equal ignoring case
  (`duplicate sheet or dashboard name: <lower-cased name>`)
- a worksheet or dashboard without a window of its own class
  (`no window for sheet: <name>`, text unchanged)
- more than one window of the same class and name (`<n> windows for sheet: <name>`)
- a window whose (class, name) matches no sheet of that class, including a window without
  a class (`window without a sheet: <name>`, text unchanged)

Thumbnail, uuid, datasource and field checks stay as they are.

## HOW

Replace the set-based window comparison with a `Counter` over `(class, name)` pairs.
Use `w.get("class", "")` so the pairs stay sortable when a window has no class.

## ALGORITHM

```
sheets = names(worksheets/worksheet) + names(dashboards/dashboard)
problems = _duplicates("sheet or dashboard name", (n.lower() for n in sheets))
own = {("worksheet", n) for worksheet names} | {("dashboard", n) for dashboard names}
windows = Counter((w.get("class", ""), w.get("name", "")) for w in root.findall("windows/window"))
problems += no window for each pair in sorted(own - windows.keys())
problems += f"{k} windows for sheet: {n}" for pairs with k > 1; window without a sheet for sorted(windows.keys() - own)
```

## DATA

List of problem strings, as before. Existing texts `no window for sheet: New`,
`window without a sheet: Sheet 1` and `duplicate sheet or ...` keep matching the existing
tests.

## TESTS

`tests/test_workbook_check.py`, using the file's existing damage pattern (replacements
on the valid sample workbook with dashboard "Dash"):

- window of "Dash" changed to `class='worksheet'` → `no window for sheet: Dash` and
  `window without a sheet: Dash`
- a second `<window class='dashboard' name='Dash'>` (with its own uuid) → `2 windows for sheet: Dash`
- dashboard renamed to `SHEET 1` (and its window) → `duplicate sheet or dashboard name: sheet 1`
- the ODD-04 shape: worksheet "Sheet 1" whose window is `class='dashboard'`, plus a
  dashboard "sheet 1" → reports a missing worksheet window and the case duplicate
- the existing "valid file has no findings" tests still pass

Slow or integration tests: `tests/test_llm_test_run.py` uses `check_workbook`; it must
still pass.
