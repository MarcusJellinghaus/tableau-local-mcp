# review-plan review log 1

## Round 1 — 2026-12-27

**Findings**:

`pr_info/steps/step_1.md:148` — medium — The issue lists the modify-connection change reply (old and new value, via `_connection_change`) as a place where secrets show, but no step tests it. Add a reply test to step 1 next to `test_structure_hides_embedded_secrets`: `tableau_modify_connection` sets `server` to `postgresql://u:marker@host` over an old value with an embedded secret. Check three things: the reply shows only `host` (or `server changed` for a hidden value), `"marker"` is not in the reply, and the workbook holds the raw value (acceptance criterion "the workbook itself is not changed by this").

**Decisions**:

tasks

- In pr_info/steps/step_1.md, next to test_structure_hides_embedded_secrets (around line 148), add a reply test for tableau_modify_connection: set `server` to `postgresql://u:marker@host` over an old value that also has an embedded secret. Assert that the change reply (built by _connection_change) shows only `host` for old and new values, or `server changed` where the value is hidden; that "marker" and the old secret do not appear in the reply; and that the saved workbook still holds the raw new value unchanged.

**Changes**:

applied
applied
