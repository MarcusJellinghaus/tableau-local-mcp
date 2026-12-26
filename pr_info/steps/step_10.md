# Step 10: colour palette

## LLM prompt

Read `pr_info/steps/summary.md`, then this file. Implement step 10 only: cases and tests first,
then the code, until they and all project checks pass. Make exactly one commit.

## WHERE

- `src/tableau_local_mcp/worksheet_xml.py` (`_color_field`, `_palette_encoding`)
- `src/tableau_local_mcp/tools/encodings.py` (`tableau_set_color_palette`)
- `src/tableau_local_mcp/tools/analysis_visuals.py` (palette reader)
- Tests: `tests/schema_cases/cases_marks.py`, `tests/tools/test_encodings.py`,
  `tests/tools/test_analysis_visuals.py`, `tests/test_round_trips.py` (case `color`)

## WHAT

Everything goes into the sheet's `<table><style>` through `_table_style_rule(table, "mark")`.
Nothing in `<worksheet><style>` and nothing on the pane encoding.

| Input | Written |
|---|---|
| `mark_color` (or, without it, the first of `custom_colors`, as documented) | `<format attr='mark-color' value='#…'/>` |
| `palette_name` | `<encoding attr='color' field='<ref>' palette='<name>' type='palette'/>` (dimension) or `type='interpolated'` (measure); `reverse='true'` when asked |
| `custom_colors`, measure | `<encoding attr='color' field='<ref>' type='custom-interpolated'><color-palette name='Custom' type='<palette_type>'><color>#…</color>…</color-palette></encoding>` |
| `custom_colors`, dimension | `<preferences><color-palette name='<sheet> <field caption>' type='regular'><color>…</color></color-palette></preferences>` (replaced when the name exists) and `<encoding attr='color' field='<ref>' palette='<that name>' type='palette'/>` |

```python
# worksheet_xml.py — shared with tableau_apply_theme (step 11)
def _color_field(table: etree._Element) -> str | None:
    """Return the column of the first <encodings>/<color> in the table's panes, or None."""

def _palette_encoding(table: etree._Element, field: str) -> etree._Element:
    """Return a fresh <encoding attr='color' field=…> in the table's mark style rule.

    An existing one for the field is removed first; ``type`` is 'interpolated' for a
    measure (ref ends in ':qk]') and 'palette' otherwise; callers add palette details.
    """

# encodings.py
def _workbook_palette(root: etree._Element, name: str, colors: list[str]) -> None:
    """Write <color-palette name=… type='regular'> into <preferences>, once per name."""
```

## HOW

- Check colours with `_check_color`; `palette_type` must be `regular`, `ordered-sequential` or
  `ordered-diverging`, else `Error`.
- `palette_name` or more than one custom colour on a sheet without a colour encoding →
  `Error: Worksheet '…' has no color encoding; add a field to Color first.` (no ⚠️ success).
- Measure or dimension: the ref ends in `:qk]`; custom colours of a measure set
  `type='custom-interpolated'` on the encoding `_palette_encoding` returns.
- The style-rule holds one `encoding[@attr='color'][@field=ref]`; `_palette_encoding`
  replaces it.
- `<preferences>` via `_insert_in_order(root, "preferences", _WORKBOOK_ORDER)` when missing.
- `palette_type` description: applies to `custom_colors` of a measure.

## ALGORITHM

```
validate inputs; field = _color_field(table) if palette or len(custom_colors) > 1 else None
if (palette or len(custom) > 1) and field is None: return error
rule = _table_style_rule(table, "mark")
if mark color: _set_format(rule, "mark-color", value)        # same upsert as formatting.py
if field: enc = _palette_encoding(table, field); fill it per the table above
```

`_set_format` is local to `formatting.py`; write the small upsert inline here (a loop over
`rule.findall("format")`) rather than sharing a two-line helper across tool modules.

## DATA

Reply lists the changes as today.

`tableau_analyze_visuals`: palettes come from
`table/style/style-rule[@element='mark']/encoding[@attr='color']` (`palette`, else the nested
`color-palette/@name`), keeping the old pane-encoding read for older workbooks.

## Size

`analysis_visuals.py` (547 lines) is at risk (summary, "600-line limit"). It holds only
`tableau_analyze_visuals`, so no tool can move out: if the palette reader would push it past 600,
put the reader as a helper (e.g. `_palette_names(table)`) into `worksheet_xml.py` next to
`_palette_encoding`, and say so here and in the commit. `encodings.py` (467 lines on main) is
at risk too: if the step would push it past 600, `tableau_set_color_palette` with its input
model and `_workbook_palette` move to a new `tools/color_palette.py` (registered in
`server.py`), unless step 9 already moved them; the step says so.

## TESTS

- Cases: `mark_color`; `palette_name` on Sheet 1 (dimension Region); `custom_colors` on a
  measure (setup: colour encoding Amount on Sheet 2); `custom_colors` on a dimension
  (xpath `//preferences/color-palette[@name='Sheet 1 Region']`).
- `test_encodings.py`: palette on a sheet without colour encoding returns `Error`; setting
  custom dimension colours twice leaves one palette of that name (the schema doesn't check
  this).
- `tests/test_worksheet_xml.py`: `_palette_encoding` called twice for one field leaves one
  encoding; `_color_field` is None without a colour encoding.
- `test_analysis_visuals.py`: the palette written above is reported.
- `test_round_trips.py`: case `color` expects
  `.//worksheet[@name='Sheet 1']/table/style/style-rule[@element='mark']/format[@attr='mark-color']`.
- Slow / integration tests: none.

If the schema rejects the `<color-palette>` in `<preferences>`, write one line to
`pr_info/.blocked.txt` and stop.
