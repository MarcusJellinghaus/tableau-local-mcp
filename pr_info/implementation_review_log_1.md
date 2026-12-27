# review-implementation review log 1

## Round 1 — 2026-12-27

**Findings**:

src/tableau_local_mcp/tools/analysis_visuals.py:68 — medium — In the overview without a name, all worksheet lines come before the dashboard and action lines in one flat `_fit` list. A workbook with many sheets therefore cuts the dashboard lines and the "N actions" line completely, with no sign they exist. This breaks the issue's rule "smallest group first when the stopping point is reached, so that one long group doesn't hide the others". The "N of M shown" total also counts the dashboard lines and the actions line as if they were items, so it is not a count of anything the user can look up.
src/tableau_local_mcp/tools/filters.py:191 — low — When `worksheet_name` is already given and the reply is cut, the closing line says "filter by worksheet_name", which cannot narrow the reply any further. The issue asks for "the parameter the tool really has". Here the closing line should be just "N of M shown".
src/tableau_local_mcp/tools/tooltips.py:455 — low — Same problem in the details reply: it ends with "filter by worksheet_name" although `worksheet_name` was already applied.
src/tableau_local_mcp/tools/workbook.py:225 — low — The number-format line joins format strings with ", " without quoting them. Common formats such as `#,##0.00` contain commas, so the list becomes ambiguous, against the rule that a name holding a comma stands in quotes. The same applies to `format {fmt}` in the field details at line 269.
src/tableau_local_mcp/tools/hyper.py:406 — low — Text cells are written as they are. A value holding a newline or " | " breaks the promised "one line per row, cells separated by ` | `" format, so rows can no longer be told apart. Escaping `\n` and `|` in `_format_cell` would fix it.

**Decisions**:

tasks

- src/tableau_local_mcp/tools/analysis_visuals.py:68 — In the overview without a name, stop putting worksheets, dashboards and the actions line into one flat `_fit` list. Treat them as separate groups and cut the smallest group first, so a long worksheet list cannot hide the dashboard lines or the 'N actions' line. Have the 'N of M shown' total count only real items the user can look up, never the summary lines. Add a test where many worksheets would fill the budget: the dashboards and the actions line must still appear, and the totals must be correct.
- src/tableau_local_mcp/tools/filters.py:191 — When `worksheet_name` is already given and the reply is cut, the closing line should say only 'N of M shown', without 'filter by worksheet_name'. Add a test for it.
- src/tableau_local_mcp/tools/tooltips.py:455 — Same fix in the details reply: when `worksheet_name` was already applied, leave 'filter by worksheet_name' out of the closing line. Add a test for it.
- src/tableau_local_mcp/tools/workbook.py:225 and :269 — Put number-format strings in quotes when they contain a comma (e.g. `#,##0.00`), both in the joined format list and in `format {fmt}` in the field details. This follows the rule that a name holding a comma stands in quotes. Add a test with a format that contains a comma.
- src/tableau_local_mcp/tools/hyper.py:406 — In `_format_cell`, escape newlines and the `|` separator in text cells, so every row stays on one line and the cells can still be told apart. Add a test with a value that contains a newline and ' | '.

**Changes**:

applied
applied
applied
applied
applied
applied

## Round 2 — 2026-12-27

**Findings**:

src/tableau_local_mcp/tools/filters.py:249 — medium — In the overview, a datasource filter's column has no datasource part (`[Calculation_1]`), so `_readable_ref` falls back to `_unbracket` and shows the internal name, not the caption (e.g. `Calculation_1` instead of `Profit Ratio`). This breaks the issue's rules "readable form in overviews" and "the internal name appears only in the details of one item". Fix: build the chain `[<ds_name>].<column>` before calling `_readable_ref`, so the caption is looked up the way it is for sheet filters. The only test (`test_overview_shows_the_filters_of_every_datasource`) uses fields whose caption equals their internal name, so it does not catch this.

**Decisions**:

tasks

- src/tableau_local_mcp/tools/filters.py:249 — In the overview, a datasource filter column without a datasource part (e.g. `[Calculation_1]`) shows its internal name. Build the full reference `[<ds_name>].<column>` before calling `_readable_ref`, so its caption is looked up the same way as for sheet filters (e.g. `Profit Ratio`, not `Calculation_1`). Add a test with a datasource filter on a field whose caption differs from its internal name: the overview must show the caption and must not contain the internal name.

**Changes**:

applied
applied

## Round 3 — 2026-12-27

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
