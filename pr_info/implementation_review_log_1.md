# review-implementation review log 1

## Round 1 — 2026-12-27

**Findings**:

src/tableau_local_mcp/dashboard_sizing.py:468 — low — `refuse=False` is passed to `_plan` by turning off `exact`. On a fixed-size dashboard whose fixed sizes already overflow the column, adding a text, title, filter or parameter control with no size gives the note meant for automatic dashboards ("Tableau may cut children off when the dashboard is that small"). Give `_plan` its own refuse flag instead of reusing `exact`.
src/tableau_local_mcp/tools/dashboard_objects.py:62 — low — The tool description still says "Objects are positioned with x/y/w/h coordinates." It doesn't mention placing the object in a container with `parent_zone_id`. Callers read this text first, so it is now partly wrong.

**Decisions**:

tasks

- In src/tableau_local_mcp/dashboard_sizing.py around line 468, stop turning off `exact` to get `refuse=False` behaviour in `_plan`. Give `_plan` its own `refuse` parameter, separate from `exact`, so a fixed-size dashboard whose fixed sizes already overflow the column keeps the fixed-size note when a text, title, filter or parameter control is added with no size, and does not get the automatic-dashboard note ('Tableau may cut children off when the dashboard is that small'). Add a test for that case that checks which note is returned.
- In src/tableau_local_mcp/tools/dashboard_objects.py around line 62, update the tool description. It still says only 'Objects are positioned with x/y/w/h coordinates.' It should also say that an object can be placed inside a layout container with `parent_zone_id`, and when x/y/w/h apply.

**Changes**:

applied
applied
applied

## Round 2 — 2026-12-27

**Findings**:

tests/test_mcp_client.py:187 — medium — `TOOL_LIST_LIMIT` goes from 88,000 to 89,000. This happened in the rebase-fix commit 5269052, whose message doesn't mention it. The issue's tool-list rule says the limit holds only if #215 is merged first or descriptions are shortened. The plan (`summary.md`) says the limit is not raised: shorten the new and existing descriptions of the touched tools first, and if that isn't enough, write `pr_info/.blocked.txt` and stop. Shorten the descriptions to get back under 88,000 and restore the limit, or get the owner's approval for the raise.

**Decisions**:

tasks

- In tests/test_mcp_client.py around line 187, set `TOOL_LIST_LIMIT` back to 88,000. Then shorten the descriptions of the tools this branch touches, both the new text and the existing text, until the tool-list test passes under 88,000 again. Keep each description accurate, including the `parent_zone_id` placement wording. If shortening can't get the list under 88,000, leave the limit at 88,000, write `pr_info/.blocked.txt` with the measured size and the reason, and stop, as the plan in `summary.md` requires.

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
