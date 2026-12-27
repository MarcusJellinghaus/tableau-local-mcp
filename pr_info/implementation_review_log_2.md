# review-implementation review log 2

## Round 1 — 2026-12-27

**Findings**:

src/tableau_local_mcp/dashboard_fits.py:112 — low — A container repaired after a removal (`_repair_container` → `_apply_fits`) produces the note "Fit on this dashboard: …" without naming the dashboard. `tableau_remove_worksheet` and the three filter tools can repair containers on several dashboards in one call, and `_remove_zones` removes duplicate notes, so the reply can't say which dashboard's fit changed. Passing the dashboard name into the repair note would fix it.
src/tableau_local_mcp/dashboard_build.py:381 — low — On automatic and range dashboards, the reference-size note is added only when a pixel value was computed (`ctx.computed`). Overflow and "no room" notes based on the guessed container length (e.g. 800px + 600px + a free chart) therefore leave out which size they were computed for, which goes against decision 5. `_set_child_size` (dashboard_sizing.py:449) always adds the note.
src/tableau_local_mcp/tools/dashboard_layout.py:323 — low — The tool description of `tableau_set_dashboard_layout` and its `w`/`h` field descriptions are unchanged. They don't say that inside a `horz`/`vert` container only the value along the container counts and becomes a fixed pixel size. That change is documented only in the docstring, which the explicit `description=` overrides.
tests/test_dashboard_sizing.py:324 — low — The tests for `_reference_size` stay in `test_dashboard_sizing.py` although the function now lives in `dashboard_reference.py`. Per the test-layout rule they belong in `tests/test_dashboard_reference.py`.

**Decisions**:

tasks

- In src/tableau_local_mcp/dashboard_fits.py (~line 112), name the dashboard in the note a repaired container produces after a removal (`_repair_container` → `_apply_fits`). Pass the dashboard name through so the note reads e.g. "Fit on dashboard '<name>': …". `_remove_zones` drops duplicate notes, so check that notes for different dashboards both survive. Add a test where `tableau_remove_worksheet` repairs containers on two dashboards and the reply names each one.
- In src/tableau_local_mcp/dashboard_build.py (~line 381), on automatic and range dashboards, add the reference-size note whenever a note is based on the guessed container length (overflow and 'no room' notes), not only when `ctx.computed` holds a pixel value. This matches `_set_child_size` in dashboard_sizing.py:449 and decision 5. Add a test, e.g. 800px + 600px + a free chart on an automatic dashboard, that checks the reference-size note is in the reply.
- In src/tableau_local_mcp/tools/dashboard_layout.py (~line 323), update the explicit `description=` of `tableau_set_dashboard_layout` and the `w`/`h` field descriptions. They must say that inside a `horz`/`vert` container only the value along the container counts, and that it becomes a fixed pixel size.
- Move the `_reference_size` tests from tests/test_dashboard_sizing.py (~line 324) to a new tests/test_dashboard_reference.py, which matches the module `dashboard_reference.py`. Update the imports.

**Changes**:

applied
applied
applied
applied
applied

## Round 2 — 2026-12-27

**Findings**:

src/tableau_local_mcp/dashboard_sizing.py:441 — low — `_set_child_size` marks a hidden target as `hidden=True`. `_plan` then leaves its size out, and `_write_sizes` and `_move_zone` skip it. So `tableau_set_dashboard_layout` on a hidden zone inside a `horz`/`vert` container writes nothing for that zone but still replies "Changed zone N". It also re-plans the zone's siblings. Before this branch the values were written. Either refuse a hidden target or write its fixed size anyway.

**Decisions**:

tasks

- Fix src/tableau_local_mcp/dashboard_sizing.py (~line 441): `tableau_set_dashboard_layout` on a hidden zone inside a `horz`/`vert` container replies "Changed zone N" but writes nothing. Make `_set_child_size` write the requested fixed size for a hidden target. `_write_sizes`/`_move_zone` must not skip it, which keeps the behaviour from before this branch. Keep the hidden zone out of the sibling plan, since it takes no room, so its siblings are not re-planned. Add a test: set the layout of a hidden zone in a `horz` container, then check that its fixed size is written and its siblings' sizes are unchanged.

**Changes**:

applied
applied

## Round 3 — 2026-12-27

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
