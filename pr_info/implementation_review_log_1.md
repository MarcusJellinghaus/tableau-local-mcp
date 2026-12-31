# review-implementation review log 1

## Round 1 — 2026-12-31

**Findings**:

src/tableau_local_mcp/dashboard_sizing.py:502 — low — Removing the last blank or web page from `[sized sheet, legend, image or sheetless container, blank/web]` frees the sheet, leaving an unfixed item beside an unsized worksheet, although Expected 6 writes such columns "as today" (fixed); Expected 5 supports the current behaviour, and `pr_info/steps/summary.md` leaves the choice to the owner.
src/tableau_local_mcp/dashboard_sizing.py:466 — low — The column test "unsized content and no free child with a sheet" is now written three times (`_free_runs`, `_plan`, `_keeps_own_height`) and must stay identical for building, adding and removing to agree; one shared predicate over `list[Child]` would remove the duplication.

**Decisions**:

tasks

- In src/tableau_local_mcp/dashboard_sizing.py, extract the column test "unsized content and no free child with a sheet" into one shared predicate over `list[Child]`, and use it in `_free_runs`, `_plan` and `_keeps_own_height` (near line 466), so that building, adding and removing cannot diverge. Keep behaviour unchanged.

**Changes**:

applied
applied

## Round 2 — 2026-12-31

**Findings**:

`src/tableau_local_mcp/dashboard_sizing.py:431` — low — Analytical: in a column with a sized child and no content yet, an added image or sheetless container is written fixed. A text or title added afterwards reads that `fixed-size` back as a user size, so the item stays fixed, unlike building the same column (same behaviour as for blanks since #250).

**Decisions**:

dismiss

**Changes**:

dismiss
