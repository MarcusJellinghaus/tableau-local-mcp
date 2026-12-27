# Summary: Dark theme: readable rows and dashboard title; hint for long notes (#228)

## Goal

`tableau_apply_theme` gives readable rows and a readable dashboard title in a dark theme.
`tableau_add_annotation` warns that a note's box doesn't grow. The theme's descriptions are
corrected and cut so the tool list stays under `TOOL_LIST_LIMIT` (the limit is not raised).

## Design changes

All changes are local to the `tableau_apply_theme` and `tableau_add_annotation` tools. No new
module, no new parameter, no change to replies.

1. **Row bands follow the background.** In the theme's row-banding pass the band colour is
   `params.row_band_color or params.background_color`. It is written in the form used today
   for `row_band_color`: `band-color` with `scope='rows'` on `pane`, `header` and `cell`, and
   `band-size='1'` with `scope='rows'` on `table`. With neither colour nothing is written, as
   today (the purge pass already removes old `band-color`). One rule for every background:
   no "dark" threshold.

2. **Dashboard title colour.** When `dashboard_background_color` is given, the dashboard's
   `<style>` gets
   ```xml
   <style-rule element='dash-title'>
     <format attr='color' value='#ffffff' />
   </style-rule>
   ```
   with `header_font_color or text_color`. Without a text colour, an existing `color` of
   that rule is removed (and the rule, when it is then empty). Without
   `dashboard_background_color` the title is not touched. Colours on the title's own text
   runs (`fontcolor`) are never touched.
   - The existing loop that removes `background-color` from the old `dashboard` rule becomes
     a small module helper `_remove_format(style, element, attr)`, used for both rules.
   - The header/title text colour (`header_font_color or text_color`) is computed once,
     before the worksheet loop, and used for sheets and the dashboard title.

3. **Descriptions.**
   - `tableau_apply_theme` docstring (518 characters, mostly internals, says DTD) is cut to
     about 155: what the tool does and what a caller must know. The `ApplyThemeInput` class
     docstring repeats the DTD claim and becomes one line.
   - `border_color`: "Cell and header border colour" instead of "Border/gridline colour".
   - README line of `tableau_apply_theme` names dashboards.
   - `tableau_add_annotation` description gets: "The box doesn't grow: give long text a
     wider range." Nothing is refused, the note's box is not changed.

## Out of scope (from the issue)

`tableau_set_worksheet_format` bands, other theme elements (grid lines, legends, …), a
transparent note box.

## Files

Modified:

| File | Change |
|---|---|
| `src/tableau_local_mcp/tools/themes.py` | band colour fallback; `dash-title` colour; `_remove_format` helper; docstrings; `border_color` description |
| `src/tableau_local_mcp/tools/annotations.py` | one sentence in the `tableau_add_annotation` description |
| `tests/tools/test_themes.py` | band and title tests (exact XML) |
| `tests/schema_cases/cases_look.py` | extend `apply_theme-background_color` and `apply_theme-dashboard_background_color` |
| `tests/description_snapshot.json` | regenerated |
| `tests/LLM_TEST_PLAN.md` | LOOK-08 check |
| `README.md` | `tableau_apply_theme` line |

Created: none (besides these plan files).

## Steps

1. Row bands follow the background (`step_1.md`).
2. Dashboard title colour (`step_2.md`).
3. Theme descriptions and README (`step_3.md`).
4. Hint for long notes (`step_4.md`).
