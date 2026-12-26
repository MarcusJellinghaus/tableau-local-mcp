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
