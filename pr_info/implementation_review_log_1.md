# review-implementation review log 1

## Round 1 — 2026-12-27

**Findings**:

`src/tableau_local_mcp/tools/worksheets_modify.py:159` — medium — `_measure_note` takes the old column order from the members of the Measure Names filter, but the members don't set that order. The `<manual-sort>` does, and without one Tableau shows the measures alphabetically. So on a table built before this change, or re-sorted in Tableau, a call that only reorders can wrongly reply "The measures are unchanged." even though the column order changes. In other cases it can wrongly say "Only the order … changed". Fix: compare against the buckets of the existing `<manual-sort>`, or against alphabetical order when there is none.
`src/tableau_local_mcp/tools/actions.py:258` — low — The set of fields "used" by the sheets only counts sheets on the source datasource. A target sheet on another datasource that does use the field still triggers the "No source or target sheet uses '…', so the highlight has no effect there yet." note.

**Decisions**:

tasks

- In src/tableau_local_mcp/tools/worksheets_modify.py (_measure_note, ~line 159), derive the old column order from the existing <manual-sort> buckets for Measure Names, falling back to alphabetical order when no <manual-sort> exists, instead of the Measure Names filter members; add tests covering a reorder-only call on a table without <manual-sort> and on a table whose <manual-sort> order differs from the filter member order, asserting the correct 'unchanged' / 'Only the order … changed' note.
- In src/tableau_local_mcp/tools/actions.py (~line 258), compute the set of fields used by source/target sheets across each sheet's own datasource(s), not only sheets on the source datasource, so a target sheet on another datasource that uses the field does not trigger the 'No source or target sheet uses …' note; add a test with a target sheet on a different datasource that uses the highlight field and assert the note is absent.

**Changes**:

applied
applied
applied

## Round 2 — 2026-12-27

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
