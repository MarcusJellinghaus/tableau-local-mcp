# review-plan review log 1

## Round 1 — 2027-01-01

**Findings**:

pr_info/steps/step_3.md:53 — high — Copies are synced only for the edited group. A nested group whose `bin/value` is renamed, removed or cascaded also has `<column>` copies in `<datasource-dependencies>`, which would keep the old labels (the issue requires copies to be updated, and no check notices). Require syncing `<calculation>` and `<aliases>` to the copies of every changed nested group, including cascade levels, and add that to the TESTS item at line 92.
pr_info/steps/step_4.md:12 — medium — No step updates the "Group, bin: changing the members or the bin size" bullet under "What has no tool yet" in `docs/workbook-structure.md`, although the issue names that section. Step 4 should reduce it to the bin size and step 5 (`step_5.md:12`) should remove it.
pr_info/steps/step_3.md:9 — low — The issue says to follow the form of a Tableau-saved sample in `tests/sample_workbooks/` if one holds a group, bin or hierarchy, but only step 1 looks, and only for hierarchies. Add the same check to steps 3 and 5.

**Decisions**:

tasks

- pr_info/steps/step_3.md: require syncing `<calculation>` and `<aliases>` to the `<column>` copies in `<datasource-dependencies>` for every changed nested group (including cascade levels) whose `bin/value` is renamed, removed or cascaded, not only for the edited group; add this to the TESTS item around line 92.
- pr_info/steps/step_4.md and step_5.md: update the "Group, bin: changing the members or the bin size" bullet under "What has no tool yet" in `docs/workbook-structure.md`: step 4 reduces it to the bin size only, step 5 removes it.

**Changes**:

applied
applied
applied
