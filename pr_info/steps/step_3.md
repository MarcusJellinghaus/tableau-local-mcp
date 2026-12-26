# Step 3: worksheet title and hidden title

## LLM prompt

Read `pr_info/steps/summary.md`, then this file. Implement step 3 only: cases and tests first,
then the code, until they and all project checks pass. Make exactly one commit.

## WHERE

- `src/tableau_local_mcp/dashboard_xml.py` (title helper, font name)
- `src/tableau_local_mcp/tools/dashboards.py` and `src/tableau_local_mcp/tools/dashboard_layout.py`
  (import at line 16, call at line 112): callers of the renamed helper
- `src/tableau_local_mcp/tools/worksheets_manage.py` (`tableau_set_worksheet_title`)
- `src/tableau_local_mcp/tools/worksheets_modify.py` (`tableau_modify_worksheet` `title`)
- `src/tableau_local_mcp/tools/worksheets_create.py` (`tableau_create_worksheet` `title`: the
  hand-built `<layout-options><title>` block, around lines 175-180)
- Tests: `tests/schema_cases/cases_look.py` (new, added to `CASES`),
  `tests/tools/test_worksheets_manage.py` (new), `tests/tools/test_worksheets_create.py` (new)

## WHAT

```python
# dashboard_xml.py
def _add_formatted_text(parent, text, font_size=None, font_color=None, font_name=None) -> etree._Element
def _set_layout_title(parent, text, font_size=None, font_color=None, font_name=None) -> None
    """Write <layout-options><title> as the first child of a dashboard or worksheet."""
def _remove_layout_title(parent) -> None
    """Remove <layout-options><title>, and <layout-options> when it is left empty."""
```

`_set_layout_title` replaces `_set_dashboard_title` (one title helper); the dashboard tools
call it unchanged otherwise. `<layout-options>` is first in both orders, so a missing one is
inserted at index 0.

## HOW

`tableau_set_worksheet_title`:

- Text: `_set_layout_title(ws, title_text, font_size, font_color, font_name)`; it checks the
  font (bad size / colour → `Error: …` via `ValueError`).
- `hide_title=True`: remove `<card type='title'>` from the sheet's window
  (`_worksheet_window(root, name)` from `worksheet_xml`, created when missing) and its
  `<strip>` if then empty; set `show-title='false'` on every dashboard `<zone>` whose `name`
  is the sheet. Doesn't touch `<worksheet><style>`.
- Setting a title restores both: adds the title card back to the window's top edge
  (`<strip size='0'><card type='title'/></strip>`) when missing, and removes
  `show-title='false'` from the sheet's zones.

`tableau_modify_worksheet` `title`: `''` → `_remove_layout_title(ws)`; else
`_set_layout_title(ws, title)`. No `<layout>` element any more.

`tableau_create_worksheet` `title`: the hand-built `<layout-options><title><formatted-text><run>`
block is replaced by `_set_layout_title(ws, params.title)`, called right after `ws` is created,
so all worksheet and dashboard titles come from the one helper (including its `<b>` / `<i>`
handling).

## ALGORITHM (hide)

```
win = _worksheet_window(root, ws_name)
for card in win.iter("card"): if card.get("type") == "title": strip = parent; remove card;
    if strip has no children: remove strip
for zone in root.iter("zone"): if zone.get("name") == ws_name: zone.set("show-title", "false")
```

## DATA

Reply texts stay as today. Docstring / `hide_title` description: hides the title in the
worksheet and on dashboards; setting a title shows it again.

## TESTS

- Cases (`cases_look.py`): set title text with font name, size, colour
  (xpath `//worksheet[@name='Sheet 1']/*[1][self::layout-options]/title//run[@fontname]`);
  `hide_title` (xpath: zone `show-title='false'`, no title card); title after hide (setup:
  hide); `tableau_modify_worksheet` with `title='T'` and with `title=''` (setup: a title).
- `test_worksheets_manage.py`: `font_size='9pt'` returns `Error`; hide then set restores the
  card and removes `show-title`.
- `test_worksheets_create.py` (new): `tableau_create_worksheet` with `title='<b>T</b>'` writes
  `<layout-options>` as the worksheet's first child with
  `title/formatted-text/run[@bold='true']` holding `T` (the form `_set_layout_title` writes;
  the old hand-built block wrote the tags into the run text).
- Existing dashboard title tests still pass.
- Slow / integration tests: none.

If the schema rejects `show-title` on `<zone>` or the window without a title card, write one
line to `pr_info/.blocked.txt` and stop.
