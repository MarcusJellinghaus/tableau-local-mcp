# review-implementation review log 2

## Round 1 — 2026-12-31

**Findings**:

`src/tableau_local_mcp/models_common.py:49` — medium — `_removal_target` returns the stripped value, so `remove_annotation` (a "contains" match, unstripped on `main`) can delete more than the call names: `text="Note 1 "` becomes `"Note 1"` and also removes "Note 10", and `text=" in "` removes every annotation containing "in". Use the strip only to detect a blank input, return the name as given, and add a test.
`src/tableau_local_mcp/tools/dashboard_items.py:459` — low — The `modify_dashboard_item` refusal still says "is in a horz/vert container" (likewise `_ignored_note` in `dashboard_xml.py`), not the caller-facing `horizontal_container`/`vertical_container` (#245, "Old words in values and texts").

**Decisions**:

tasks

- In `src/tableau_local_mcp/models_common.py:49` (`_removal_target`), use the stripped value only to detect and refuse a blank input, and return the name exactly as given, so that the "contains" match in `remove_annotation` cannot delete more than the call names (e.g. `"Note 1 "` must not also remove "Note 10", and `" in "` must not match every text containing "in"). Add a test for this, and check that other callers of `_removal_target` behave correctly with the unstripped value.
- Replace the old words "horz/vert container" with the caller-facing `horizontal_container`/`vertical_container` in the `modify_dashboard_item` refusal at `src/tableau_local_mcp/tools/dashboard_items.py:459` and in `_ignored_note` in `dashboard_xml.py` (#245, "Old words in values and texts"). Update any tests that assert these texts.

**Changes**:

applied
applied
applied

## Round 2 — 2026-12-31

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
