# review-plan review log 1

## Round 1 — 2026-12-27

**Findings**:

pr_info/steps/step_2.md:52 — medium — `_affected_actions` decides by the source sheets, but `_action_sheets` returns `None` for sources when an action's source names no worksheet or dashboard. The plan doesn't say whether such an action is changed, skipped or treated as shared. Define it and add a test case.
pr_info/steps/step_2.md:76 — medium — The choice between `new` and `quote(new)` depends on which name alternative matched. For an old name with no special characters (e.g. `Region`) both alternatives are the same, so the plain one always matches. A new name with a space then lands unencoded inside `%3C…%3E`. Base the choice on whether the delimiters are encoded, and test it with a new name that has a space.
pr_info/steps/step_2.md:96 — medium — The issue requires renaming in the `field-captions` of filter actions as well as highlight actions, but only a highlight action is tested. Add a filter-action case.
pr_info/steps/step_2.md:91 — medium — No test (step 2 or step 3) renames a field that exists only as a raw connection column. That is the issue's main case (`cust_rgn_cd`), where `_editable_column` creates the `<column>` and `own=` must skip the raw column. Also missing: a rename of a group and of a bin (the issue's scope), and a test that a set or parameter can't be renamed.
pr_info/steps/step_1.md:38 — medium — `field_uses.py` is at 599 lines, and switching `_read_captions` from `findall` to collecting `name` and `inner` per match (with brackets removed) will likely add lines. The only fallback named covers the datasource-action fix. Give a concrete way out: put the link-caption helper (e.g. `_link_captions(text) -> list[str]`) in `field_rename.py` and call it from the scan.
pr_info/steps/step_3.md:5 — medium — Step 3 is very large: a new tool, five tools removed, two messages, about 20 test files, schema cases and three snapshots. Only removing the old tools breaks tests, so it can split in two: (a) add `tableau_set_field_properties` with its tests (81 tools), then (b) remove the five tools and adapt the tests, counts, messages and snapshots (76).
pr_info/steps/step_3.md:71 — low — The issue decides "Old → new for each property", but the description reply is only `added|changed|removed|unchanged`. That is a reasonable change from the issue, but it isn't stated as one in `summary.md`.
pr_info/steps/step_2.md:44 — low — "A field captioned with the old name" in another datasource doesn't say whether a field without a caption, which shows its internal name, counts as shared.

**Decisions**:

tasks

- pr_info/steps/step_2.md (~line 52): define what `_affected_actions` does with an action whose source names no worksheet or dashboard (`_action_sheets` returns `None` for sources): changed, skipped or treated as shared. State the rule and add a test case for such an action.
- pr_info/steps/step_2.md (~line 76): choose between `new` and `quote(new)` by whether the delimiters around the matched name are URL-encoded (`%3C…%3E`), not by which name alternative matched. Add a test that renames a plain old name (e.g. `Region`) inside encoded delimiters to a new name with a space, and expect the new name encoded.
- pr_info/steps/step_2.md (~line 96): add a test that renames a field in the `field-captions` of a filter action, next to the existing highlight-action case.
- pr_info/steps/step_2.md / step_3.md (~line 91): add tests for (a) renaming a field that exists only as a raw connection column (e.g. `cust_rgn_cd`): `_editable_column` creates the `<column>` and `own=` skips the raw column; (b) renaming a group; (c) renaming a bin; (d) a set or parameter can't be renamed and gets a clear error.
- pr_info/steps/step_1.md (~line 38): `field_uses.py` is at 599 lines. Plan a concrete way out: put the link-caption parsing in a helper in `field_rename.py` (e.g. `_link_captions(text) -> list[str]`, returning names with brackets removed) and call it from the `_read_captions` scan, so `field_uses.py` doesn't grow past the limit.
- pr_info/steps/step_3.md: split step 3 in two: (a) add `tableau_set_field_properties` with its tests (tool count 81); (b) remove the five old tools and adapt the tests, tool counts, messages, schema cases and snapshots (76). Renumber the later steps and update summary.md to match.
- pr_info/steps/step_2.md (~line 44): define whether a field without a caption in another datasource, which shows its internal name, counts as 'captioned with the old name' (shared) when that internal name equals the old name. Add a test for the case.

**Changes**:

applied
applied
applied
applied
applied
applied
applied
applied
