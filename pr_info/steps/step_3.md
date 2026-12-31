# Step 3: `text`, `font_size`, `font_color`

## LLM prompt

> Read issue #263, `pr_info/steps/summary.md` and `pr_info/steps/step_3.md`. Step 2 is done.
> Implement step 3 only, tests first.

## WHERE

- `src/tableau_local_mcp/tools/dashboard_item_modify.py`
- `tests/tools/test_dashboard_failures.py`

## WHAT

```python
text: str | None         # "text: the new text (<b>, <i> allowed)"
font_size: str | None    # "text, title: font size in whole points, e.g. '12'"
font_color: str | None   # "text, title: font color as #RRGGBB"

def _replace_text(
    zone: etree._Element, text: str, font_size: str | None, font_color: str | None
) -> list[str]           # names of the dropped settings
def _set_run_fonts(
    runs: list[etree._Element], font_size: str | None, font_color: str | None
) -> None
def _restyle_dashboard_title(
    db: etree._Element, font_size: str | None, font_color: str | None
) -> None
```

Table: `text` adds `text`, `font_size`, `font_color`; `title` adds `font_size`, `font_color`.

## HOW

- Imports: `_add_formatted_text`, `_check_font`, `_has_text`, `_set_layout_title` from
  `dashboard_xml`; `_LINE_BREAK` from `dashboard_layout_xml`.
- `text` on a title, checked before the table: `The title's text is changed with
  modify_dashboard (title). That resets its font size and colour; set them again here.`
- `text` without visible characters (`_has_text`): refused, naming `remove_dashboard_item`.
  `_check_font` checks size and colour.
- `text` given: `_replace_text`. Only a font input: `_set_run_fonts` on all runs of the text
  zone, or `_restyle_dashboard_title` for a title.
- "No changes specified" message lists all inputs.
- Tool description and docstrings name the new inputs and that the title's text stays with
  `modify_dashboard`.

## ALGORITHM

```
_replace_text:
  old = attribute dicts of the runs whose text is not only line breaks (_LINE_BREAK)
  shared = items present in every dict of old (empty if old is empty)
  new = _add_formatted_text(zone, text, font_size, font_color)
  set each shared item on each new run that lacks that attribute
  remove the old <formatted-text>; zone.insert(0, new)   # must stay first
  return sorted(names in old - names in shared - names of the given font inputs)

_restyle_dashboard_title:
  no run of layout-options/title has text -> _set_layout_title(db, "<Sheet Name>", size, color)
  else _set_run_fonts(runs, size, color)
```

## DATA

Extra reply note: `Not kept, because only part of the old text had it: bold, fontsize.`

## TESTS

- `tests/tools/test_dashboard_item_modify.py`:
  - new text keeps shared size, colour, font name, alignment, bold; mixed ones are dropped
    and named; line-break runs don't count
  - `text` with one font input: the input wins, the other shared settings stay
  - `<b>`/`<i>` in the new text add to the kept settings
  - `<formatted-text>` stays first and `<zone-style>` last; place and size unchanged
  - font only: text, bold and italic parts stay
  - title: font on own title text; title without text gets `<Sheet Name>`
  - refused: `text` on title; `text`/font inputs on kinds that don't take them; empty `text`
    and tags only; bad size or colour
  - device note: shown for a text zone; not for a title font change
- `tests/tools/test_dashboard_failures.py`: update the exact-match "No changes specified"
  assertion to the message that lists all inputs.
- `tests/schema_cases/cases_item_content.py`: new text, font on a text, font on a title
  without own text.
- `tests/schema_cases/reply_cases_dashboards.py`: one reply case with a dropped setting
  (setup adds a partly bold text); regenerate with `UPDATE_REPLY_SNAPSHOT=1`.
- Tool snapshots and `TOOL_LIST_LIMIT` as in step 2.
- Slow or integration tests: none.
