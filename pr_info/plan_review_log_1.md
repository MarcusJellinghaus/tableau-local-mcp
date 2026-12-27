# review-plan review log 1

## Round 1 — 2026-12-27

**Findings**:

pr_info/steps/step_8.md:27 — medium — The group info dict gives `qualified_name`, `qualified_ref`, derivation and type, but not `prefixes`, `prefix`, `base_prefix` or `suffix`. `_resolve_sheet_field` and `tableau_modify_worksheet` both call `_check_prefix(info["prefix"])`, so an empty prefix would refuse every group. State the values (e.g. `prefixes=("none",)`, suffix `nk`) next to the direct `qualified_name`.
pr_info/steps/step_7.md:31 — medium — `_resolve_field_full` will now return sets to every caller, not only the tools on shelves and filters. That includes action mappings and reference lines (via `_resolve_sheet_field`), formatting (`_resolve_any_field`), tooltips (which add no dependencies, so a set there gets no column instance), `_field_matcher`, `_member_datatype` and `_split_field_input`. The step says no tool needs a change but never says what these callers do with a `<group>` that has no role or datatype. Name the intended behaviour and add a test for tooltips and reference lines (works or refused cleanly).
pr_info/steps/step_7.md:17 — medium — `tools/filters_worksheet.py` is at 582 lines, and the issue lists it as close to the 600-line limit. Step 3 adds reply notes to both add tools, and this step adds the In/Out handling in `_member` and the `values` text. Neither step says how the file stays under 600 lines (a helper moved out, or an allowlist entry).
pr_info/steps/step_6.md:47 — medium — The TESTS item misses an existing test this step breaks. `tests/tools/test_groups_bins.py:94` expects "A group named 'G' already exists". `_check_new_field_name` answers "A field named 'G' already exists in datasource …". List that test, and any bin or schema pair case with the old wording, as changed.
pr_info/steps/step_7.md:24 — low — The new `_match_set` does the same match as the existing `_find_set` in `set_xml.py` (caption or internal name, case ignored). Build `_find_set` on `_match_set`, or move it with `_sets`, so the set lookup exists only once.
pr_info/steps/step_8.md:25 — low — After this step, a typed `[none:<group>:nk]` gives `qualified_name='[<group>]'` with no `typed_name`. `_field_matcher` then can't match an old `[none:G:nk]` filter or sort when the user types that form. Step 3 keeps `typed_name` for exactly this case; set it for the group form change too.
pr_info/steps/step_3.md:94 — low — The test that `tableau_remove_worksheet_filter` still removes an old `usr:` filter must use the typed form `usr:<field>:qk`. A plain name already matches any prefix, so with a plain name the test would pass without the `typed_name` change.

**Decisions**:

tasks

- In pr_info/steps/step_8.md (around line 27), list every key of the group info dict next to the direct `qualified_name`: `prefixes`, `prefix`, `base_prefix` and `suffix`, with their values (e.g. `prefixes=("none",)`, `prefix="none"`, suffix `nk`). This keeps `_check_prefix(info["prefix"])` in `_resolve_sheet_field` and `tableau_modify_worksheet` from refusing groups.
- In pr_info/steps/step_7.md (around line 31), list the callers of `_resolve_field_full` that will now get sets back: action mappings and reference lines via `_resolve_sheet_field`, formatting via `_resolve_any_field`, tooltips, `_field_matcher`, `_member_datatype` and `_split_field_input`. For each, state what happens with a `<group>` that has no role or datatype (supported, or refused with a clear message). Add TESTS items for a set used in a tooltip and in a reference line.
- In pr_info/steps/step_7.md (around line 17), say how `tools/filters_worksheet.py` stays under 600 lines after the step 3 reply notes and the step 7 In/Out handling in `_member` and the `values` text. Name the helper(s) that move to another module. Do not plan an allowlist entry.
- In pr_info/steps/step_6.md TESTS (around line 47), add the existing tests that change: `tests/tools/test_groups_bins.py:94`, which expects "A group named 'G' already exists", must expect the `_check_new_field_name` wording "A field named 'G' already exists in datasource …". Also list any bin or schema pair case that has the old wording.
- In pr_info/steps/step_7.md (around line 24), plan one shared set lookup: build `_find_set` in `set_xml.py` on the new `_match_set`, or move it with `_sets`, so the caption/internal-name match with case ignored exists only once.
- In pr_info/steps/step_8.md (around line 25), have a typed `[none:<group>:nk]` input set `typed_name` next to `qualified_name='[<group>]'`, as step 3 does. Then `_field_matcher` still matches old `[none:G:nk]` filters and sorts. Add a test for this.
- In pr_info/steps/step_3.md (around line 94), the test that `tableau_remove_worksheet_filter` still removes an old `usr:` filter must pass the typed form `usr:<field>:qk`, not the plain field name. Otherwise the test passes without the `typed_name` change.

**Changes**:

applied
applied
applied
applied
applied
applied
applied
applied

## Round 2 — 2026-12-27

**Findings**:

pr_info/steps/step_5.md:55 — high — The list of existing tests to change misses two reply cases that will break. `tests/schema_cases/reply_cases_fields.py:119` and `:134` (`save_workbook-backup` and `save_workbook-no_backup`) hide `Region` as setup. In the schema-case base workbook, Sheet 1 has `Region` on Rows and on colour (`tests/schema_cases/schema_case.py:62`, `:66`). Once this step lands, both setups are refused. They must hide an unused field instead.
pr_info/steps/step_10.md:27 — medium — The `hidden-field` rule only reads `_sheet_refs` (shelves, filters, sorts, encodings, pages, slices). A hidden measure that a sheet shows only through Measure Values is therefore never reported. Step 5 (decision 3) counts Measure Values as a direct use, and the sheet breaks the same way. Include the Measure Values measures (the quantitative column instances behind `[Multiple Values]`), or state that they are left out on purpose, and add a test.
pr_info/steps/step_3.md:19 — low — After this step, `_resolve_field_ref` in `tools/tooltips.py` (docstring lines 87 and 95: "usr = user calculation (calculated field)", "usr:… for calculated measures") and the comment at `tools/sorts.py:167` are wrong. Row-level calculations get `sum:`/`ctd:`. Add both to WHERE so the wording follows `_measure_prefix`.

**Decisions**:

tasks

- In pr_info/steps/step_5.md (around line 55), add `tests/schema_cases/reply_cases_fields.py:119` and `:134` (`save_workbook-backup` and `save_workbook-no_backup`) to the existing tests that change. Both hide `Region` as setup, but Sheet 1 of the base workbook uses `Region` on Rows and colour (`tests/schema_cases/schema_case.py:62`, `:66`). After this step that hide is refused, so the setups must hide a field no sheet uses.
- In pr_info/steps/step_10.md (around line 27), have the `hidden-field` rule also check the measures a sheet shows through Measure Values: the quantitative column instances behind `[Multiple Values]`. This matches step 5 decision 3, which counts Measure Values as a direct use. Add a TESTS item for a hidden measure that a sheet uses only through Measure Values.
- In pr_info/steps/step_3.md WHERE (around line 19), add two places whose wording must follow `_measure_prefix`: the `_resolve_field_ref` docstring in `tools/tooltips.py` (lines 87 and 95, which say `usr` is used for calculated fields and measures) and the comment at `tools/sorts.py:167`. Row-level calculations now get `sum:`/`ctd:`.

**Changes**:

applied
applied
applied
applied

## Round 3 — 2026-12-27

**Findings**:

pr_info/steps/step_8.md:37 — high — The rule "write no `<column-instance>` when `qualified_name` equals the column's name" also matches the hand-built `[:Measure Names]` and `[Multiple Values]` infos in `tools/worksheets_create.py:209-241`. Their `qualified_name` equals their column name, and today `_add_dependencies` writes an instance for each. After step 8, `tableau_create_worksheet` with `measure_filter` (the WS-10 path) would silently stop writing those instances. The step neither lists nor tests that change. Key the rule on `_is_group(column_elem)`, or add a test that the `measure_filter` dependencies don't change.
pr_info/steps/step_3.md:80 — medium — `_check_sheet_fields` collects `info["note"]`, but the hand-built Measure Names and Multiple Values info dicts in `tools/worksheets_create.py:209-241` have no `note` or `typed_name` key. Reading them with `info["note"]` raises KeyError in `tableau_create_worksheet` with `measure_filter`. State that a missing key counts as no note (`.get("note", "")`), or that those dicts get the two keys.

**Decisions**:

tasks

- In pr_info/steps/step_8.md (around line 37), base the 'no `<column-instance>`' rule on `_is_group(column_elem)`, not on `qualified_name` matching the column's name. Otherwise it also matches the hand-built `[:Measure Names]` and `[Multiple Values]` infos in `tools/worksheets_create.py:209-241`, and `tableau_create_worksheet` with `measure_filter` silently stops writing their instances. Add a TESTS item that the `measure_filter` dependencies stay the same.

**Changes**:

applied
applied

## Round 4 — 2026-12-27

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
