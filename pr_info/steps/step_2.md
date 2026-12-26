# Step 2 — `tableau_set_worksheet_title`: optional `title_text`, text and visibility independent

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_2.md`) only.
Write the tests first, see them fail, then implement. One commit: tests + implementation, all
project checks passing.

## WHERE

- `src/tableau_local_mcp/tools/worksheets_manage.py` — `SetWorksheetTitleInput`,
  `tableau_set_worksheet_title`
- `src/tableau_local_mcp/worksheet_xml.py` — `_show_title` also clears `show-title="0"`
- `tests/tool_snapshot.json` — regenerated
- `tests/test_mcp_client.py` — `TOOL_LIST_LIMIT`, only if the limit test fails
- `tests/tools/test_titles_and_texts.py` — add tests

## WHAT

```python
title_text: str | None = Field(
    default=None,
    description="Title text; <field> placeholders such as '<Sheet Name>'. Omit to keep the current text.",
)
hide_title: bool | None = Field(
    default=None,
    description="True hides the title in the worksheet and on dashboards, False shows it again",
)
```

Tool description, kept short: `"Set, hide or show a worksheet title with font, size and color.
Without title_text the current text is kept."` Update the function docstring to the four rules.

In `_show_title`: `zone.get("show-title") in ("false", "0")`; docstring says `'0'` counts too.

## HOW

All checks run before the workbook is changed; `_set_layout_title` checks the font before it
changes anything, and runs before `_hide_title` / `_show_title`.

## ALGORITHM

```
if any font option is not None and not title_text: return "Error: font_name, font_size and font_color need title_text."
if title_text is None and hide_title is None: return "Error: Give title_text, hide_title or both."
find worksheet (error as today)
write = bool(title_text) or (title_text == "" and hide_title is None)
if write: _set_layout_title(ws, title_text, fonts...)   # ValueError → "Error: ..."
_hide_title(root, name) if hide_title else _show_title(root, name)
```

## DATA

Replies (each followed by the `**Important:** Call tableau_save_workbook ...` line as today):

| Case | First line |
|---|---|
| written, hidden | `✅ Set title on **S**: "x", hidden in the worksheet and on dashboards` |
| hidden only | `✅ Hidden title on **S**; its text is kept` |
| shown only | `✅ Shown title on **S**; its text is kept` |
| written, shown | `✅ Set title on **S**: "x"` (as today) |

## TESTS

Add to `tests/tools/test_titles_and_texts.py`; set an "Old" title on Sheet 1 of
`dashboard_workbook` first where a kept text is checked. Error cases also assert the workbook
is unchanged (`etree.tostring` of the cached tree before and after).

- Every row of the issue's table:
  - `hide_title=True` + `title_text="New"` + `font_size="14"`: runs `["New"]` with
    `fontsize="14"`, no title card, sheet zone `show-title="false"`, reply names text and hiding.
  - `hide_title=True`, `title_text` omitted / `""`: text "Old" kept, hidden.
  - `hide_title=False` + `"New"`: written, card back, zone without `show-title`.
  - `hide_title=False`, `title_text` omitted / `""` after hiding: "Old" kept, card back, zone shown.
  - Neither given: error.
  - `title_text=""` without `hide_title`: `layout-options/title/formatted-text` exists with no runs.
- Font options without text: `font_name`, `font_size`, `font_color` each with (omitted,
  `hide_title=True`), (omitted, `hide_title=False`), (omitted, no `hide_title`), (`""`, no
  `hide_title`): the error saying font options need `title_text` (never "Give title_text,
  hide_title or both."), unchanged.
- Invalid font with `hide_title=True` and a text (`font_size="9pt"`): error, unchanged.
- `show-title="0"` set by hand on the sheet zone, then `hide_title=False`: the attribute is gone.

Regenerate the snapshot: run `tests/test_tool_snapshot.py` with env `UPDATE_TOOL_SNAPSHOT=1`,
check that the only diff is `title_text` leaving `required`, rerun without the variable. If the
tool-list size test in `tests/test_mcp_client.py` fails, raise `TOOL_LIST_LIMIT` by the measured
excess.

Slow or integration tests: `tests/test_tool_snapshot.py`, `tests/test_mcp_client.py`,
`tests/schema_cases/test_schema_cases.py` (title cases in `cases_look.py` must still pass).
