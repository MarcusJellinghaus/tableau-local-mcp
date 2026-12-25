# Step 11 — `analysis_visuals.py`: report all sort forms

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_11.md`). Implement step 11 only:
> write the tests in `tests/tools/test_analysis_visuals.py` (new) first, see them fail, then change
> `src/tableau_local_mcp/tools/analysis_visuals.py`. All checks must pass; finish with one commit.

## WHERE

- `src/tableau_local_mcp/tools/analysis_visuals.py` (`_analyze_worksheet`, "Sorts" block)
- `tests/tools/test_analysis_visuals.py` (new; uses the `write_twb` and `run_tool` fixtures)

## WHAT

`_analyze_worksheet` — the loop `for sort in table.findall(".//sort")`.

## HOW

- Import `_SORT_TAGS` from `tableau_local_mcp.xml_helpers`.
- Replace `table.findall(".//sort")` with `table.iter(*_SORT_TAGS)`. The dict built per sort
  (`column`, `direction`, `using`) stays.

## ALGORITHM

None (one-line change).

## DATA

`info["sorts"]`: list of `{"column", "direction", "using"}` dicts, now including `computed-sort`,
`manual-sort`, `natural-sort` and `alphabetic-sort`.

## TESTS

`tests/tools/test_analysis_visuals.py`:
- Worksheet with a `computed-sort` and a `natural-sort` in its view → `tableau_analyze_visuals`
  (`AnalyzeVisualsInput(filepath=…, worksheet_name=…)`) reply lists both columns under "Sorts" and the
  `using` field of the computed sort (fails today: no sorts listed).

Slow / integration tests: none.
