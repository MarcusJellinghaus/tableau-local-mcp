# review-implementation review log 1

## Round 1 — 2027-01-02

**Findings**:

src/tableau_local_mcp/tools/field_properties.py:345 — low — The size-change note checks only the member's `level`, not the filter's `column`. An action filter (or other set/crossjoin filter) with bin members would be told to be set again with `add_worksheet_filter`, which can't set it; it should stay under "Still list old bin values" (from reading the code, not run).
docs/architecture/architecture.md:445 — low — The inserted `bin_values` import line splits the `annotation_xml` sentence, so `formula_text` and `value_keys` now read as imports of `bin_values` instead of `annotation_xml`.

**Decisions**:

tasks

- In src/tableau_local_mcp/tools/field_properties.py:345, make the size-change note check the filter's `column` as well as the member's `level`. Action filters and other set/crossjoin filters with bin members, which `add_worksheet_filter` cannot set, must stay under "Still list old bin values" instead of being told to be set again with that tool. Add a test for this case.
- In docs/architecture/architecture.md:445, move the inserted `bin_values` import line so it no longer splits the `annotation_xml` sentence. `formula_text` and `value_keys` must read as imports of `annotation_xml` again, and the `bin_values` import must stand as its own complete statement.

**Changes**:

applied
applied
applied

## Round 2 — 2027-01-02

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
