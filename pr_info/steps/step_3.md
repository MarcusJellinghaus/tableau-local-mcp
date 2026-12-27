# Step 3: Theme descriptions and README

## LLM prompt

Read `pr_info/steps/summary.md` and this file. Implement step 3 only, then make all checks
pass. One commit. Steps 1 and 2 are done.

## WHERE

- `src/tableau_local_mcp/tools/themes.py` — docstring of `tableau_apply_theme`, docstring of
  `ApplyThemeInput`, description of `border_color`
- `README.md` — the `tableau_apply_theme` line
- `tests/description_snapshot.json` — regenerated

## WHAT

1. `tableau_apply_theme` docstring body (the part before `Returns:`, which clients see):
   replace the purge/inject/DTD text with about 155 characters, e.g.
   > Apply colours and fonts to worksheets and, with dashboard_name, a dashboard. Without
   > row_band_color, rows are banded in the background colour: no visible bands.

   Keep `Returns:` and `Raises:` as they are.
2. `ApplyThemeInput` docstring: one line, `"""Input for tableau_apply_theme."""`.
3. `border_color` description: `"Cell and header border colour, #RRGGBB or #AARRGGBB;
   '#00000000' hides it."`
4. README: `` - `tableau_apply_theme`: Apply a visual theme across worksheets and a dashboard. ``

## HOW

No code change. Regenerate the description snapshot with `UPDATE_TOOL_SNAPSHOT=1` on
`tests/test_tool_snapshot.py`, review the diff (only the theme's description and
`border_color` change), then rerun without the variable.

## DATA

None.

## TESTS

No new test. Existing guards: `test_descriptions_match_snapshot`,
`test_descriptions_have_no_cut_sections`, `test_tool_list_size_budget`
(`TOOL_LIST_LIMIT` is not changed).

Slow or integration tests: none.
