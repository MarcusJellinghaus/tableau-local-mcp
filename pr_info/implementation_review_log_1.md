# review-implementation review log 1

## Round 1 — 2026-12-31

**Findings**:

`src/tableau_local_mcp/tools/worksheets_manage.py:303` — low — `title_font_name=""` counts as a font input (`is not None`) but is never written (`if font_name`). On a sheet without its own title it creates a `<Sheet Name>` title. With `title`, it drops the old fonts without the "old font was dropped" note. An empty value should be refused or treated as left out.
`src/tableau_local_mcp/tools/dashboard_items.py:380` — low — The `modify_dashboard_item` description (also the `w`/`h` inputs) still says "horz/vert container", while `add_dashboard_item` and `modify_dashboard_layout` now use `horizontal_container`/`vertical_container` (#245 decision 11, old words).
`src/tableau_local_mcp/dashboard_xml.py:239` — low — The `add_dashboard_item` refusal for a wrong `container_id` says "not a horz or vert container", which are no longer the item type words the caller passes.

**Decisions**:

tasks

- In src/tableau_local_mcp/tools/worksheets_manage.py (around line 303), make an empty `title_font_name=""` behave consistently: refuse it with a clear error before anything is written. It must not count as a font input that creates a `<Sheet Name>` title or silently drops the old title fonts. Add a test for this, covering a sheet without its own title and a call that also passes `title`.
- In src/tableau_local_mcp/tools/dashboard_items.py (around line 380), replace "horz/vert container" in the `modify_dashboard_item` description and its `w`/`h` input descriptions with `horizontal_container`/`vertical_container`, matching `add_dashboard_item` and `modify_dashboard_layout` (#245 decision 11).
- In src/tableau_local_mcp/dashboard_xml.py (around line 239), reword the wrong-`container_id` refusal from "not a horz or vert container" to use the caller-facing item types `horizontal_container`/`vertical_container`. Update any test that asserts the old message.

**Changes**:

rebase-needed

**Escalate reason**: rebase
