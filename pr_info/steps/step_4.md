# Step 4 — Sheet and dashboard backgrounds

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_4.md`)
for issue #191 (decisions 5, 6 and 8). Write the tests first, then the code.

## WHERE

- `src/tableau_local_mcp/tools/formatting.py` (`tableau_set_worksheet_format`)
- `src/tableau_local_mcp/tools/themes.py` (`tableau_apply_theme`)
- `src/tableau_local_mcp/worksheet_view.py` (`_analyze_worksheet`: the sheet background
  is read from `table`, so the describe output never loses it between commits)

## WHAT

```python
# themes.py
def _dashboard_style(dash: etree._Element) -> etree._Element:
    """Find or create the dashboard's <style>, at its place (_DASHBOARD_ORDER)."""
```

## HOW

- `tableau_set_worksheet_format`: `background_color` goes to `("table",
  "background-color", …)` instead of `worksheet`. When it is given, also remove
  `background-color` from the sheet's `worksheet` rule (decision 8); `font-family` and
  other formats in `worksheet` stay.
- `tableau_apply_theme`, sheets:
  - background loop over `("table", "pane", "header", "cell")` instead of `worksheet`;
    the `subtotal`/`total` variants stay on pane, header and cell. The first pass already
    purges every old `background-color`, so no extra clean-up.
  - header and title colour: `params.header_font_color or params.text_color`, as already
    done for the font family.
- `tableau_apply_theme`, dashboard (when `dash` is not None):
  - `dashboard_background_color` → `background-color` in `style-rule element='table'`;
    remove `background-color` from an old `dashboard` rule (the rule goes if left empty).
  - `background_color or dashboard_background_color` given → `background-color` in
    `style-rule element='dash-subtitle'`, value `background_color` if given, else the
    dashboard colour. `_set_fmt` updates an existing entry instead of adding a second.
  - `_dashboard_style` replaces today's hand-written insertion and is used for both. It
    is called only when `background_color` or `dashboard_background_color` is given, so
    a call with `dashboard_name` and, say, only `font_family` leaves no empty `<style>`.
- `_analyze_worksheet`, `worksheet_formatting`: formats of the `worksheet` rule
  **without** `background-color` (Tableau ignores it there), then
  `background-color=<value>` from the `table` rule only (`table` also holds `band-size`,
  which is not read), then the `cell-…` entries as today.
- Descriptions: `background_color` (also shades the sheet titles on `dashboard_name`),
  `dashboard_background_color`, `dashboard_name`, `text_color` (also headers and titles
  without `header_font_color`), `header_font_color`. Shorten to stay under
  `TOOL_LIST_LIMIT`.

## ALGORITHM

```
title_bg = background_color or dashboard_bg
if dash is not None and title_bg:          # no colour → no <style> is created
    style = _dashboard_style(dash)
    if dashboard_bg: set table background; drop background-color from 'dashboard' rule
    _set_fmt(rule 'dash-subtitle', 'background-color', title_bg)
```

## DATA

- Sheet: `<style-rule element='table'><format attr='background-color' value='#0B0D17' /></style-rule>`
  (`band-size` may sit in the same rule).
- Dashboard: `<style><style-rule element='table'>…background…</style-rule><style-rule element='dash-subtitle'>…</style-rule></style>`.
- Replies unchanged.

## TESTS

- `tests/tools/test_formatting.py`: background in `table`, not `worksheet`; an old
  `worksheet` background is removed, its `font-family` stays.
- `tests/tools/test_themes.py`: background in `table` (and pane/header/cell), none in
  `worksheet`; `text_color` without `header_font_color` colours `header` and `title`;
  dashboard background in `table`, old `dashboard` background removed; `dash-subtitle`
  from `background_color`, else from the dashboard colour; an existing white
  `dash-subtitle` is updated, not duplicated; `<style>` at its schema place;
  `dashboard_name` with only `font_family` writes no `<style>` on the dashboard. Update the
  helper `_dashboard_colour`. The existing test "theme without a background removes an
  existing one" keeps passing.
- `tests/test_worksheet_view.py`: a `table` background is read into
  `worksheet_formatting`; a `worksheet` background is not; `band-size` in `table` is not
  shown; `font-family` in `worksheet` still is.
- `tests/tools/test_describe_workbook_visuals.py`: after `tableau_set_worksheet_format`
  with `background_color` the details show `background-color=<value>`.
- `tests/schema_cases/cases_look.py`, `tests/schema_cases/reply_cases_format.py`: xpaths
  for `table` and `dash-subtitle`.
- Snapshots: `tests/description_snapshot.json`; `tests/reply_snapshot.json` only if a
  reply changes.
- Slow/integration tests exercising this step: `tests/schema_cases/`,
  `tests/test_tool_snapshot.py`, `tests/test_mcp_client.py`.
