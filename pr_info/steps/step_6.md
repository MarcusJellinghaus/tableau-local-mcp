# Step 6: worksheet format

## LLM prompt

Read `pr_info/steps/summary.md`, then this file. Implement step 6 only: cases and tests first,
then the code, until they and all project checks pass. Make exactly one commit.

## WHERE

- `src/tableau_local_mcp/tools/formatting.py` (`tableau_set_worksheet_format`)
- Tests: `tests/schema_cases/cases_look.py`, `tests/tools/test_formatting.py`

## WHAT

All 11 options write into `<table><style>` through `_table_style_rule(table, element)` and the
module's existing `_set_format(rule, attr, value, field=None, scope=None)`. No
`<worksheet><style>`, no `font-color`, and no empty style rules.

| Option | Rule | Format(s) |
|---|---|---|
| `background_color` | `worksheet` | `background-color` |
| `font_name` | `cell` | `font-family` |
| `font_size` | `cell` | `font-size` |
| `font_color` | `cell` | `color` |
| `border_color` | `cell` | `border-color` |
| `border_style` | `cell` | `none` → `border-style='none'`; `thin` / `medium` → `border-style='solid'` + `border-width` 1 / 2 |
| `header_font_size` | `header` | `font-size` |
| `header_font_color` | `header` | `color` |
| `mark_transparency` | `mark` | `mark-transparency` |
| `mark_border_color` | `mark` | `stroke-color` |
| `row_band_color` | `pane`, `header`, `cell` | `band-color` with `scope='rows'`; `table` rule `band-size='1'` with `scope='rows'` (as `tableau_apply_theme`) |

## HOW

- Check everything before touching the tree: colours with `_check_color` (from
  `dashboard_xml`), font sizes with `_check_font`, `border_style` in
  `{none, thin, medium}`, `mark_transparency` in 0–255. Failures → `Error: …`.
- Worksheet without `<table>` → `Error`.
- Build the list `(element, attr, value, scope)` first; no options → the existing
  "No format changes specified." reply; then write each through `_table_style_rule` /
  `_set_format`.

## ALGORITHM

```
formats = []  # (element, attr, value, scope)
for each given option: validate; formats += its rows from the table above
if not formats: return "No format changes specified."
for element, attr, value, scope in formats:
    _set_format(_table_style_rule(table, element), attr, value, scope=scope)
```

## DATA

Reply lists the changes as today. Tool description: "Applies to the worksheet's table style."

## Size

`formatting.py` (500 lines) is at risk (summary, "600-line limit"). If the step would push it
past 600, `tableau_format_field` with its input model moves to a new `tools/formatting_field.py`
(registered in `server.py`; it doesn't use `_set_format`, which stays with `tableau_set_axis`
and `tableau_set_worksheet_format`), and the step says so.

## TESTS

- Cases: one per option (11), each with an xpath on
  `//worksheet[@name='Sheet 1']/table/style/style-rule[@element='…']/format[@attr='…']`;
  `border_style='thin'` checks `border-width='1'`.
- `test_formatting.py`: `font_color='red'` returns `Error`; `font_size='9pt'` returns `Error`;
  nothing is written under `<worksheet><style>`.
- `tests/test_failed_calls.py` case `format_no_changes` still passes.
- Slow / integration tests: none.
