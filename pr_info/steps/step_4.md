# Step 4 — Title: font options alone restyle the title (LOOK-08)

## LLM prompt

Read `pr_info/steps/summary.md` and this file, then implement step 4 only: tests first,
then the code, then make all checks pass. One commit.

## WHERE

- `src/tableau_local_mcp/tools/worksheets_manage.py` — `tableau_set_worksheet_title`,
  new private `_restyle_title`, tool `description=` and docstring
- `tests/tools/test_titles_and_texts.py` (change one test), new
  `tests/tools/test_title_fonts.py`
- `tests/description_snapshot.json` (regenerated)

## WHAT

```python
def _restyle_title(
    ws: etree._Element,
    font_size: str | None,
    font_color: str | None,
    font_name: str | None,
) -> None:
    """Set the fonts on every run of the title; a title without text gets <Sheet Name>."""
```

Uses `_check_font` and `_set_layout_title` from `dashboard_xml.py`.

## ALGORITHM

```
_check_font(font_size, font_color)
runs = ws.findall("layout-options/title/formatted-text/run")
if no run has non-blank text:
    _set_layout_title(ws, "<Sheet Name>", font_size, font_color, font_name); return
for run in runs: set fontname / fontsize / fontcolor for each option given
```

In `tableau_set_worksheet_title`:

```
fonts_given = any font option is not None
blank_text  = title_text is not None and not title_text.strip()
fonts_given and blank_text              -> ToolFailure (today's message)
no title_text, no hide_title, no fonts  -> ToolFailure ("Give title_text, hide_title or a font option.")
has_text                                -> _set_layout_title(...)            (as today)
title_text is None and fonts_given      -> _restyle_title(...)
title_text == "" and hide_title is None -> empty title                        (as today)
hide_title True  -> _hide_title; hide_title False, or title_text given -> _show_title
font-only call with hide_title None     -> visibility left alone
```

## HOW

Success replies stay the existing ones: any write → `Set title of '<name>'.`, with
`hide_title` → `Set and hid title of '<name>'.` (`tests/reply_snapshot.json` unchanged).
One error text changes: `Give title_text, hide_title or both.` becomes
`Give title_text, hide_title or a font option.` Bold, italics and separate runs stay because only attributes are set.
Update the docstring's rules and the tool description ("font options alone change the
font and keep the text").

## DATA

`<run bold='true' fontsize='14'>Sales</run>`; no title → one run `<Sheet Name>` with the
fonts.

## TESTS

- `tests/tools/test_titles_and_texts.py`: `test_font_options_without_text_are_an_error`
  keeps only the cases with an empty or blank `title_text`
  (`empty-text`, `blank-hide`, `blank-show`).
- `tests/tools/test_titles_and_texts.py`: `test_set_title_without_text_or_hide_title_is_an_error`
  (line 381) asserts the new error text `"Give title_text, hide_title or a font option."`.
- `tests/tools/test_title_fonts.py`:
  - font only on a title with bold and italic runs → text, runs and bold/italic kept,
    font set on every run
  - font only on a sheet without a title → one run `<Sheet Name>` with the font
  - font only on an empty title (written by `title_text=""`) → `<Sheet Name>`
  - font only leaves the title card / hidden state as it was (hidden stays hidden)
  - font with `hide_title=True` → restyled and hidden
  - bad font size with font only → error, workbook unchanged
  - result passes the schema and adds no checker finding
- Regenerate `tests/description_snapshot.json` (`UPDATE_TOOL_SNAPSHOT=1`), tool list under
  `TOOL_LIST_LIMIT`. The 1,544-character budget is shared across epic #195; if the added
  words don't fit, stop and ask the owner instead of raising the limit.
- Slow / integration: `tests/test_tool_snapshot.py`, `tests/test_mcp_client.py`.
