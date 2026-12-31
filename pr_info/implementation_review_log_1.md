# review-implementation review log 1

## Round 1 — 2026-12-31

**Findings**:

src/tableau_local_mcp/field_lookup.py:516 — low — since 4c1afc2, `add_sort` or `add_worksheet_filter` on an aggregated text or yes/no field no longer replaces a `none:` entry an older version wrote, because `_legacy_ref` covers measures only, so the broken entry stays beside the new `usr:` one (from reading the code, not run).
src/tableau_local_mcp/tooltip_refs.py:186 — low — since 4c1afc2, `_field_info` never returns a `none:` prefix for an aggregated field, so this `_is_aggregated(col)` branch is unreachable and the `_tooltip_info` docstring describing it is stale.

**Decisions**:

tasks

- At src/tableau_local_mcp/field_lookup.py:516, first confirm with a test that `add_sort` and `add_worksheet_filter` on an aggregated text or yes/no field leave an older `none:` entry beside the new `usr:` one (the finding comes from reading the code only). If confirmed, extend the `_legacy_ref` handling to cover these aggregated fields as well as measures, so the old entry is replaced. Keep the regression test, covering both tools.
- At src/tableau_local_mcp/tooltip_refs.py:186, verify that `_field_info` can no longer return a `none:` prefix for an aggregated field. If so, remove the unreachable `_is_aggregated(col)` branch and update the `_tooltip_info` docstring to match the current behaviour.

**Changes**:

applied
applied
applied
