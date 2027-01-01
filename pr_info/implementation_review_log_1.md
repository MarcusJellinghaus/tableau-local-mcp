# review-implementation review log 1

## Round 1 — 2027-01-01

**Findings**:

`src/tableau_local_mcp/tools/groups_bins.py:372` — medium — Moving a member that is in no bin to the "Other" label (`target == other`, `held` empty) adds no note, so `move_members={"Other": ["Gizmoo"]}` replies only "Changed group 'Devices'." and the typo is invisible. The issue requires "added, was in no group" to be reported; `tests/tools/test_modify_group.py:455` asserts the silent behaviour for `Doohickey`.
`src/tableau_local_mcp/value_places.py:238` — medium — `_remove_member` climbs only `union` and `except`, so a label inside a `crossjoin` tuple (multi-field filter or set such as "Exclusions (…)") is refused with "Set 'X' would be empty" or "The filter … shows only 'Y'" even when other tuples remain. The refusal blocks a valid removal, gives a false reason, and no group test covers a crossjoin.
`src/tableau_local_mcp/tools/groups_bins.py:478` — low — A nested group's label emptied by the cascade (e.g. "Leisure" in "Sector") is never named in the reply. `_follow_labels` returns only owners, so the "Cleaned up 'Toys' in: …" line does not say that another group lost a label.

**Decisions**:

tasks

- In `src/tableau_local_mcp/tools/groups_bins.py` (around line 372): when `move_members` sends a member to the "Other" label and that member is in no group (`target == other`, `held` empty), add a note to the reply naming the member and saying it was in no group, so a typo such as `Gizmoo` is visible. Word it to match what actually happens to the file. Update the test at `tests/tools/test_modify_group.py:455`, which asserts the silent behaviour for `Doohickey`, to assert the note.
- In `src/tableau_local_mcp/value_places.py` (around line 238): make `_remove_member` handle a member inside a `crossjoin` tuple (multi-field filter or set such as "Exclusions (…)"). Removing that member must remove its whole tuple, and the set or filter must be refused as empty or single-value only if no other tuples really remain. Add group tests for the crossjoin case: one where other tuples remain and the removal succeeds, and one where none remain and it is refused.
- In `src/tableau_local_mcp/tools/groups_bins.py` (around line 478): when the cascade empties and removes a label in a nested group (e.g. "Leisure" in "Sector"), name that group and label in the reply, not only the owners returned by `_follow_labels`. Add a test that asserts this.

**Changes**:

applied
applied
applied
applied

## Round 2 — 2027-01-01

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
