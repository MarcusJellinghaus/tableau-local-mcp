# review-implementation review log 1

## Round 1 — 2026-12-27

**Findings**:

src/tableau_local_mcp/dashboard_sizing.py:563 — medium — `_repair_container` throws away the note from `_apply_fits`, so removing the filling child (via `remove_zone_id`, `tableau_remove_worksheet` or the filter tools) changes another sheet's dashboard fit without saying so. That goes against decision 3 ("The reply says so"), which decision 8 applies to repairs. It also hides the "no window, no fit set" case from the user. `_remove_zones` could return the notes so the callers can add them to their replies.
src/tableau_local_mcp/dashboard_sizing.py:254 — medium — `_fixed_value` is a copy of `dashboard_xml._fixed_dimension` (dashboard_xml.py:159), line for line. `dashboard_xml` already imports `dashboard_sizing`, so the function can live once in `dashboard_sizing` and `dashboard_xml` can import it.
src/tableau_local_mcp/dashboard_sizing.py:208 — low — `_plan` treats `rest <= 0` as overflow even when a free child exists, so a sum exactly equal to the container's length gives the message "The sizes add up to 1200 px, more than the container's 1200 px". The refusal is right (no room left), but the message is wrong when the sum is equal; it should say no room is left for the child without a size.
src/tableau_local_mcp/dashboard_build.py:53 — low — `_ZONE_MAX` and `_DIMENSION` repeat `dashboard_sizing._WHOLE` and `dashboard_sizing._DIMENSION`, which `dashboard_build` already imports from. Import them instead of defining them again.

**Decisions**:

tasks

- In src/tableau_local_mcp/dashboard_sizing.py around line 563, stop discarding the note returned by `_apply_fits` in `_repair_container`: return it, have `_remove_zones` collect and return the repair notes, and have its callers (`remove_zone_id`, `tableau_remove_worksheet`, the filter tools) add those notes to their replies, including the 'no window, no fit set' case. Add a test that removing the filling child reports the changed fit in the reply.
- Remove the duplicate `_fixed_value` in src/tableau_local_mcp/dashboard_sizing.py:254 / `_fixed_dimension` in src/tableau_local_mcp/dashboard_xml.py:159: keep one definition in `dashboard_sizing` and have `dashboard_xml` import it.
- In `_plan` (src/tableau_local_mcp/dashboard_sizing.py:208), when the given sizes add up to exactly the container's length and a child without a size exists, refuse with a message saying no room is left for the child without a size, instead of 'more than the container's N px'. Keep the overflow message for sums greater than the length. Add a test for the equal-sum case.
- In src/tableau_local_mcp/dashboard_build.py:53, delete the local `_ZONE_MAX` and `_DIMENSION` definitions and import `_WHOLE` and `_DIMENSION` from `dashboard_sizing` instead.

**Changes**:

rebase-needed

**Escalate reason**: rebase
