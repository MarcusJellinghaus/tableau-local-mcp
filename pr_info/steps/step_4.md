# Step 4: worksheet size

## LLM prompt

Read `pr_info/steps/summary.md`, then this file. Implement step 4 only: cases and tests first,
then the code, until they and all project checks pass. Make exactly one commit.

## WHERE

- `src/tableau_local_mcp/tools/worksheets_manage.py` (`tableau_set_worksheet_size`)
- Tests: `tests/schema_cases/cases_look.py`, `tests/tools/test_worksheets_manage.py`

## WHAT

`tableau_set_worksheet_size` writes `<viewpoint><zoom type='…'/></viewpoint>` in the sheet's
window instead of `fit` / `width` / `height` on `<view>`.

```python
_ZOOM = {"standard": None, "fit-width": "fit-width", "fit-height": "fit-height",
         "entire-view": "entire-view"}
```

## HOW

- Unknown `fit` → `Error: Invalid fit. Use: standard, fit-width, fit-height, entire-view`.
- `fit='fixed'` → `Error: A fixed worksheet size has no form in the workbook; use a dashboard size.`
- Window: `_worksheet_window(root, name)` (created when missing).
- `<viewpoint>` goes between `<cards>` and `<simple-id>` (worksheet window order:
  cards, viewpoint, simple-id); `<zoom>` after an optional `<current-page>`, else first child.
- `standard` removes `<zoom>` (and `<viewpoint>` when left empty); with no zoom present it
  changes nothing and replies so (a "no change" reply that doesn't start with ✅).
- `width` / `height` stay in the input model (snapshot); their descriptions say they are not
  supported. `fit` description lists the four modes.

## ALGORITHM

```
zoom_type = _ZOOM[fit]   # errors handled before
win = _worksheet_window(root, ws_name)
vp = win.find("viewpoint") or insert new <viewpoint> before win.find("simple-id") (else append)
zoom = vp.find("zoom")
if zoom_type is None: remove zoom (and empty vp); else: zoom = zoom or insert; zoom.set("type", zoom_type)
```

## DATA

Reply as today: `✅ Set size mode on **…** → **fit-width**`.

## TESTS

- Cases: `fit-width`, `fit-height`, `entire-view` (xpath
  `//window[@name='Sheet 1']/viewpoint/zoom[@type='entire-view']`); `standard` after a setup
  that set `entire-view`.
- `test_worksheets_manage.py`: `fixed` returns `Error`; nothing is written to `<view>`.
- `tests/test_failed_calls.py` case `worksheet_size` (bogus fit) still passes.
- Slow / integration tests: none.
