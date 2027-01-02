# review-implementation review log 1

## Round 1 — 2027-01-02

**Findings**:

I've finished checking the source changes against issue #268. This was a static review with no files changed and no checks run.

`src/tableau_local_mcp/value_places.py:193` — medium — `_next_step` returns nothing for `place.owner == "shared filter"` (a worksheet filter shared across sheets, which `_owner` gets from `<shared-view>`), so "... shows only 'X'; change or remove it first." and the range variant still don't name `add_worksheet_filter` / `remove_worksheet_filter` as the issue's group j requires; no test covers this case.

`src/tableau_local_mcp/value_places.py:197` — low — A data source filter (`owner` "data source '...'") gets the same "change or remove it first." with no tool named (`add_data_source_filter` / `remove_data_source_filter`).

`src/tableau_local_mcp/xml_helpers.py:199` — low — In a workbook with no parameters, a formula using `[Parameters].[Zzz]` ends here with "describe_workbook shows the names" (analytical, from `formula_fields.py:230`) instead of naming `list_parameters` as the issue requires for an unknown parameter.

**Decisions**:

tasks

- In `src/tableau_local_mcp/value_places.py` (`_next_step`, around line 193), handle `place.owner == "shared filter"` so that both the single-value and range refusal messages name `add_worksheet_filter` / `remove_worksheet_filter` as the next step, as group j of issue #268 requires. Add a test covering a worksheet filter shared across sheets.
- In `src/tableau_local_mcp/value_places.py` (`_next_step`, around line 197), make the refusal for a data source filter (owner "data source '...'") name `add_data_source_filter` / `remove_data_source_filter` instead of only "change or remove it first." Add a test for this case.
- Make a formula referencing an unknown parameter (e.g. `[Parameters].[Zzz]`) name `list_parameters` in its error, as issue #268 requires, including when the workbook has no parameters. The reviewer traced this path from `formula_fields.py:230` to `xml_helpers.py:199`, where it ends with "describe_workbook shows the names". This was found by static reading, so reproduce it first. Keep the message for unknown non-parameter fields unchanged, and add a test for the no-parameters case.

**Changes**:

applied
applied
applied
applied

## Round 2 — 2027-01-02

**Findings**:

`src/tableau_local_mcp/tools/tooltips.py:160` — medium — An unknown parameter in a tooltip reference (`<[Parameters].[Zzz]>`, `is_params` branch) is refused with "Unknown field … in datasource 'Parameters'. list_fields shows the names.", which points to the wrong tool; it should name `list_parameters`, as `formula_fields.py` does for formulas, and needs a test (found by reading the code, not run).

**Decisions**:

tasks

- In `src/tableau_local_mcp/tools/tooltips.py` (around line 160, the `is_params` branch), make the refusal for an unknown parameter reference in a tooltip (`<[Parameters].[Zzz]>`) name `list_parameters` as the next step, consistent with the formula path in `formula_fields.py`, instead of "list_fields shows the names". This was found by static reading, so reproduce it first. Keep the message for unknown non-parameter fields unchanged, and add a test for the unknown-parameter tooltip case.

**Changes**:

applied
applied

## Round 3 — 2027-01-02

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
