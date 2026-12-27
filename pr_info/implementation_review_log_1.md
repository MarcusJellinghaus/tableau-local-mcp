# review-implementation review log 1

## Round 1 — 2026-12-27

**Findings**:

I found no critical, high or medium problems in this branch for #192. The three findings below are all low.

`src/tableau_local_mcp/formula_text.py:71` — low — The formula reader doesn't recognise the `RAWSQLAGG_*` functions as aggregated. A formula using them is treated as per-row, gets `sum:` on the sheet, and Tableau shows a red pill.
`src/tableau_local_mcp/field_lookup.py:512` — low — A filter written with `usr:` by an earlier version on a per-row calculation isn't replaced when a new filter on that field is added (the new one gets `sum:`). The broken old filter stays next to the new one.
`src/tableau_local_mcp/tools/sets.py:121` — low — The existing-set check uses the set name with its outer spaces, while the later name check strips them. A name like `' S '` for an existing set gets the general "field already exists" message, without the pointer to `tableau_modify_set`.

**Decisions**:

tasks

- In src/tableau_local_mcp/formula_text.py (around line 71), treat the RAWSQLAGG_* functions (RAWSQLAGG_BOOL, RAWSQLAGG_DATE, RAWSQLAGG_DATETIME, RAWSQLAGG_INT, RAWSQLAGG_REAL, RAWSQLAGG_STR) as aggregate functions, so a calculation that uses them is classed as aggregated and gets `usr:` on the sheet instead of `sum:`. Add a test that a RAWSQLAGG_* formula is detected as aggregated.
- In src/tableau_local_mcp/field_lookup.py (around line 512), when a new filter is added on a per-row calculation, also find and replace an existing filter on the same field that an earlier version wrote with the `usr:` prefix, so the broken old filter does not stay next to the new `sum:` one. Add a test with a workbook holding such a legacy `usr:` filter.
- In src/tableau_local_mcp/tools/sets.py (around line 121), strip the outer spaces from the set name before the existing-set check, the same way the later name check does, so a name like ' S ' for an existing set gets the message that points to tableau_modify_set. Add a test for that case.

**Changes**:

applied
applied
applied
applied
