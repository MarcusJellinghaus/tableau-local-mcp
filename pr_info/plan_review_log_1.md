# review-plan review log 1

## Round 1 — 2026-12-26

**Findings**:

pr_info/steps/step_2.md:90 — medium — The scan skips the member groupfilters of a `[:Measure Names]` filter and leaves them to step 3. But step 3 (`step_3.md:34`) returns `[]` when no shelf holds `[Multiple Values]`. A Measure Names filter on such a sheet is then never reported, although the issue lists "Measure Names filter" as a place and requires "every use is reported". #108 would then remove a field this filter still references. Report the members as `filter` whenever `_measure_values` returns nothing.
pr_info/steps/step_2.md:92 — medium — "Read per element: every attribute" also reads `caption` attributes and the `name` of sheets, dashboards and actions. A bracketed caption such as "Share of [Amount]" then becomes a false use of Amount. This contradicts the issue's rule "Captions aren't references" (only two exceptions). Exclude `caption` and the owner's own `name` from the scanned attributes, and add a bracketed-caption case to the false-match tests.
pr_info/steps/step_1.md:59 — medium — In the `_resolve_chain` fallback, `name = r.name if chain else _escape_name(r.name)` always takes `r.name`, because `chain` is never empty. For a one-name chain like `[sum:Amount:qk]`, `_qualifier_readings` returns the plain name `Amount`, which never matches the bracketed stored names, so the fallback never finds anything. The condition must be whether `r.name` is already a bracketed chain (`_is_name_chain(r.name)`).
pr_info/steps/step_3.md:57 — medium — The TESTS item uses the `sample` fixture in `tests/test_field_uses.py`. That fixture is defined in `tests/tools/conftest.py`, so tests at the top level of `tests/` can't use it. Build the 26.3 copy from `llm_test_setups.SAMPLE`/`_edit` instead, or move the sample case to a test under `tests/tools/`.
pr_info/steps/step_6.md:5 — medium — One commit holds about 55 hand-built workbooks that must each pass the schema check, plus every place and owner fix those cases turn up, plus the possible module split. That is too large for one TDD step and likely needs several fix-and-commit rounds. Split it into steps for sheet, datasource and dashboard/story/workbook places.
pr_info/steps/step_6.md:13 — low — `tests/tools/test_field_uses_places.py` tests the core module `field_uses.py`, so by the mirror rule it belongs in `tests/` next to `tests/test_field_uses.py`.

**Decisions**:

tasks

- pr_info/steps/step_2.md:90 — When `_measure_values` returns nothing (no shelf holds `[Multiple Values]`), report the member groupfilters of a `[:Measure Names]` filter as `filter` uses instead of leaving them to step 3. Add a test: a Measure Names filter on a sheet without `[Multiple Values]` reports its member fields.
- pr_info/steps/step_2.md:92 — Do not scan `caption` attributes or the owner's own `name` attribute (sheets, dashboards, actions). Keep only the two caption exceptions the issue names. Add a bracketed-caption case such as "Share of [Amount]" to the false-match tests and expect no use of Amount.
- pr_info/steps/step_1.md:59 — In the `_resolve_chain` fallback, replace `name = r.name if chain else _escape_name(r.name)` with a check on whether `r.name` is already a bracketed chain (`_is_name_chain(r.name)`), so that a one-name chain like `[sum:Amount:qk]` resolves against the bracketed stored names.
- pr_info/steps/step_3.md:57 — The `sample` fixture lives in `tests/tools/conftest.py`, so `tests/test_field_uses.py` cannot use it. Build the 26.3 sample copy in that test from `llm_test_setups.SAMPLE`/`_edit` instead.
- pr_info/steps/step_6.md:5 — Split step 6 into separate TDD steps, each with its own commit: sheet places, datasource places, and dashboard/story/workbook places. Each step lists its own hand-built workbooks and any place or owner fixes they need. Renumber the following steps and update references to them.
- pr_info/steps/step_6.md:13 — Under the mirror rule, place the places tests for the core module `field_uses.py` in `tests/test_field_uses_places.py`, not `tests/tools/`. Update every step file that names this path.

**Changes**:

applied
applied
applied
applied
applied
applied
applied

## Round 2 — 2026-12-26

**Findings**:

pr_info/steps/step_2.md:108 — high — `_find_uses` builds its key from "elem name", but `_known_fields` (which step 5 `_targets` and step 6 `_check_place` use to find `elem`) also returns raw connection columns, whose stored name comes from `_field_column`, and metadata-records, which have no `name` attribute. The key then becomes `(ds, None)` or the wrong name, so a field without its own `<column>` (likely Amount in the sample) gets no uses, and the step 3 and step 5 sample tests can't pass as planned. Say how the stored name and caption come from `elem`, e.g. through the `_Field` whose `elem is elem`, and add a TESTS case for a field known only from a metadata-record.
pr_info/steps/step_2.md:91 — medium — The rule that skips the owner's own `name` covers only sheets, dashboards, stories and actions. Every other attribute is read, so the `name='[Region]'` of the field's `<column>` counts as an owner-`both` reference of the set `[Region]`, and the set's own `<group name='[Region]'>` counts as a use of the field. The set search then also reports "field Region", which contradicts the expected result in this step's own TESTS item (rows B, filter C, formula InRegion). Extend the skip to the `name` of datasource children (column, group).
pr_info/steps/step_2.md:55 — medium — Step 2 packs owners, context datasources, the place table, skip rules, roles, the set/field rule, caption references, custom SQL, the Measure Names filter, `slices` and nested worksheets into one commit, with 13 test bullets. That is likely to take several fix-and-commit rounds. Split it into (a) owners, places, skip rules and roles, and (b) the special references: set/field owner, captions and placeholders, custom SQL, Measure Names members.
pr_info/steps/step_4.md:26 — low — "r.owner != 'set' unless field is a group" accepts every owner for a queued set, including `field`-owner instances of a field with the same name. A set's indirect uses then pick up the field's uses. For a group, accept only `set` and `both`.

**Decisions**:

tasks

- pr_info/steps/step_2.md:108 — State that `_find_uses` takes the stored name and caption from the `_Field` whose `elem is elem`, not from `elem.get('name')`. That way raw connection columns (name from `_field_column`) and metadata-records (no `name` attribute) get the right key, not `(ds, None)`. Add a TESTS case for a field known only from a metadata-record, and expect its uses to be reported.
- pr_info/steps/step_2.md:91 — Extend the skip of the owner's own `name` attribute to datasource children (`<column>`, `<group>`). Then a field's `<column name='[Region]'>` is not a reference to the set `[Region]`, and the set's `<group name='[Region]'>` is not a use of the field. Make sure this step's TESTS item for the set search still expects only rows B, filter C and formula InRegion.
- pr_info/steps/step_2.md:55 — Split step 2 into two TDD steps, each with its own commit and test bullets: (a) owners, context datasources, the place table, skip rules and roles; (b) the special references: the set/field owner rule, captions and placeholders, custom SQL, Measure Names members, `slices` and nested worksheets. Renumber the following steps and update references to them.
- pr_info/steps/step_4.md:26 — Replace "r.owner != 'set' unless field is a group" with explicit owner matching: for a queued group or set, accept only references whose owner is `set` or `both`, so that `field`-owner instances of a field with the same name are not counted. Add a test where a set and a field share a name and the set's indirect uses exclude the field's uses.

**Changes**:

applied
applied
applied
applied
applied

## Round 3 — 2026-12-26

**Findings**:

pr_info/steps/step_3.md:46 — high — The owner filter `accepted = {"set", "both"} if elem.tag == "group"` applies to every `<group>`, not only when a set and a field share a name. Two cases break: a direct `<group>` that is not a set (a combined field or an action group; step 2 itself names "group" as a kind, and `_sets` keeps only `ui-builder='filter-group'`) and a set whose name no field shares. Their shelf instances, such as `[none:Combined:nk]`, resolve through `column-instance` to owner `field` and are dropped. The tool then answers "No use found", and #108 would remove a field that is still in use, which breaks "Every use is reported". The fix: apply the `io`/`field` split only when a `<column>` and a `<group>` of the datasource share the stored name, and otherwise accept every owner. Add a TESTS case: a combined-field `<group>` on rows is found.
pr_info/steps/step_5.md:26 — high — The indirect walk copies the same rule (`accepted = {"set", "both"} if field.tag == "group"`). A formula or sheet reached through a non-set group, or through a set without a same-named field, via a `none:` instance is therefore never reported as an indirect use. Use the same shared-name condition as step 3, and add a TESTS case for indirect use through a combined-field group.

**Decisions**:

tasks

- pr_info/steps/step_3.md:46 — Restrict the owner filter to name collisions. Accept only `set`/`both` owners when a `<column>` and a `<group>` in the same datasource share the stored name. Otherwise, including non-set groups (combined fields, action groups) and sets that no field shares a name with, accept every owner, so that `column-instance` references with owner `field` (e.g. `[none:Combined:nk]`) are kept. Add a TESTS case where a combined-field `<group>` on rows is reported as a use.
- pr_info/steps/step_5.md:26 — In the indirect walk, replace `accepted = {"set", "both"} if field.tag == "group"` with the same shared-name condition as step 3, ideally one shared helper so the two can't drift apart. Add a TESTS case where a formula that references a combined-field group through a `none:` instance is reported as an indirect use.

**Changes**:

applied
applied
applied

## Round 4 — 2026-12-26

**Findings**:

pr_info/steps/step_2.md:103 — high — The scan reads every `expression` attribute as a formula. That includes the URL action's `<link expression='https://…'>`, where `_split_formula` treats the `//` of `https://` as a line comment (`formula_text.py:25`). Every bracketed reference after it is dropped, for example `<[federated.x].[none:Region:nk]>`, the placeholder form Tableau writes. So a field used only in a URL action is reported as "No use found", and #108 would remove it. The issue says "Use `_split_formula` only for formulas" and "Every use is reported". Read the `formula` attribute of `<calculation>` and the `expression` of `<groupfilter>` as formulas, and read link expressions as plain text with `_CHAIN_RE`. No test covers this case (analytical, not probed): add a TESTS case for a URL action whose link holds a bracketed field reference.

**Decisions**:

tasks

- pr_info/steps/step_2.md:103 — Run `_split_formula` only on real formulas: the `formula` attribute of `<calculation>` and the `expression` attribute of `<groupfilter>`. Read other `expression` attributes, such as a URL action's `<link expression='https://…'>`, as plain text and match bracketed chains with `_CHAIN_RE`, so the `//` in `https://` is not read as a comment. Add a TESTS case: a field referenced only through a URL action link placeholder (e.g. `<[federated.x].[none:Region:nk]>`) is reported as an action use.

**Changes**:

applied
applied

## Round 5 — 2026-12-26

**Findings**:

pr_info/steps/summary.md:30 — high — CI's file-size gate (`mcp-coder check file-size --max-lines 600`, `.github/workflows/ci.yml:146`) applies on every commit, but the plan only checks the 600-line split in step 9. `field_uses.py` grows in steps 1–5 (the reading helpers, the place table, the scan, the special references, Measure Values and the indirect walk) and gets more fixes in steps 7–8. If it passes 600 lines earlier, every step from then until step 9 fails CI. The gate also counts test files: `tests/test_field_uses.py` (about 45 cases with inline XML over steps 1–5) and `tests/test_field_uses_places.py` (about 56 hand-built workbooks over steps 7–9) are likely to pass 600 lines too, and no step plans for that. Make the split a rule for whichever step crosses the limit, and say how each test file is split (for example one places test file per step 7/8/9).
pr_info/steps/step_10.md:19 — medium — The measure list is added only to encoding entries. But `_measure_values` (step 4) also finds `[Multiple Values]` on rows and cols. With Measure Values on a shelf, `tableau_analyze_visuals` would still show the bare `[Multiple Values]`, so the issue's "lists the measures behind `Multiple Values`" is only partly met. Add the list after `[Multiple Values]` on rows and cols too, and add a TESTS case for it.

**Decisions**:

tasks

- pr_info/steps/summary.md:30 — Make the 600-line file-size limit (CI `check file-size --max-lines 600`) a rule for every step, not just step 9. Any step that would push `src/tableau_local_mcp/field_uses.py`, `tests/test_field_uses.py` or `tests/test_field_uses_places.py` past 600 lines splits that file in the same commit. State the planned splits up front: one places test file per places step (sheet, datasource, dashboard/story/workbook); split `tests/test_field_uses.py` by topic (reading helpers, scan/special references, indirect walk) once it nears the limit; and name the module split for `field_uses.py` (e.g. the reading helpers and place table in their own module) so it can happen in whichever step crosses the limit.

**Changes**:

applied
applied
