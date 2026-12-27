# review-implementation review log 1

## Round 1 — 2026-12-27

**Findings**:

extract_values.py:189 — low — With `table_name` set in a .twbx, a field that exists only in another table is dropped from the hits. The reply then says "No field 'X' in extract …" and lists 'X' among the available fields. It should say the field is in a different table.
extract_values.py:92 — low — `_hyper_connections` only reads hyper connections under `<extract>` or at the top level. A .twbx with a live connection to a packaged .hyper keeps it under `connection[@class='federated']/named-connections`, so `field` is always refused there with "No datasource of the workbook uses extract".

**Decisions**:

tasks

- extract_values.py:189 — when `table_name` is set and the field is not in that table but exists in another table of the extract, return a message saying the field is in a different table (naming that table) instead of 'No field X in extract …' while listing X as available. Add a test covering this case.
- extract_values.py:92 — extend `_hyper_connections` to also find hyper connections nested under `connection[@class='federated']/named-connections/named-connection/connection[@class='hyper']` (live connections to a packaged .hyper in a .twbx), so `field` is not refused for such workbooks. Add a test with a .twbx sample whose datasource uses a federated live connection to a packaged .hyper.

**Changes**:

applied
applied
applied — this needed one more change in extract_values.py. A field that isn't stored in the .hyper now counts as a calculated field, bin, group or set only if it really is one (it has a <calculation>, is a <group>, or is a parameter). Before, a field from another connection joined into the same live datasource was wrongly refused as a calculated field.

## Round 2 — 2026-12-27

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
