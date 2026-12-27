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

## Round 2 — 2026-12-27

**Findings**:

src/tableau_local_mcp/tools/sorts.py:241 — low — A new sort replaces an existing one only when the stored column is exactly the new ref. An older broken sort on the same field stays next to the new one: a group written `[none:<group>:nk]`, or a per-row calculation written with `usr:`. Filters already handle both forms through `_remove_same_field_filters` and `_legacy_ref`.
src/tableau_local_mcp/tools/sorts.py:193 — low — `sort_by_field` now finds sets and groups too, so a sort by a set writes `using='[ds].[io:<set>:nk]'` without any refusal. Reference lines and action mappings refuse a set for the same kind of misuse.
tests/tools/test_hidden_fields.py:510 — low — The "group" and "set" cases of `test_field_no_sheet_uses_directly_is_hidden` never put the group or set on a sheet. Hiding the source field of a group that a sheet uses is therefore untested, although `_add_dependencies` now copies that field into the sheet's dependencies.

**Decisions**:

tasks

- In src/tableau_local_mcp/tools/sorts.py (around line 241), when a new sort is added, also remove an existing sort on the same field that is stored in an older broken form: a group written as `[none:<group>:nk]`, or a per-row calculation written with `usr:`. Reuse the same matching that filters use (`_remove_same_field_filters` / `_legacy_ref`) rather than duplicating it. Add tests for both legacy forms.
- In src/tableau_local_mcp/tools/sorts.py (around line 193), refuse a set as `sort_by_field` with a clear error, the same way reference lines and action mappings refuse a set, instead of writing `using='[ds].[io:<set>:nk]'`. Add a test for the refusal.
- In tests/tools/test_hidden_fields.py (around line 510), extend the "group" and "set" cases of `test_field_no_sheet_uses_directly_is_hidden`, or add a new test, so that the group or set is placed on a sheet. Then check that hiding the group's or set's source field is handled correctly, given that `_add_dependencies` copies that field into the sheet's dependencies.

**Changes**:

applied
applied
applied
applied

## Round 3 — 2026-12-27

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
