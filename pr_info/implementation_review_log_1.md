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
