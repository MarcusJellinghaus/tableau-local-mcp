# review-implementation review log 1

## Round 1 — 2026-12-27

**Findings**:

src/tableau_local_mcp/tools/dashboard_layout.py:473 — low — `set_dashboard_size` with `size_type="range"` replies only "to range." and doesn't give the resulting bounds. The bounds that weren't sent keep their old values, so the caller can't see the final range. That is the same reason the fixed reply shows both sides ("one side may not have been sent").
src/tableau_local_mcp/tools/worksheets_combo.py:179 — low — the two mark notes don't say which measure each one belongs to. When both measures use the same renamed mark (e.g. Density twice), the reply repeats the same note: "Mark type: Density (written as Heatmap). Mark type: Density (written as Heatmap)."
src/tableau_local_mcp/tools/dashboards.py:274 — low — the note "Title saved, but not shown" is now the only reply text outside `tableau_save_workbook` that says "saved". Since no reply reminds the caller to save any more, an LLM could read it as "the workbook was saved". Wording such as "Title set, but not shown" would be clearer, matching `_TITLE_NOT_SHOWN` in `modify_dashboard`.

**Decisions**:

tasks

- In src/tableau_local_mcp/tools/dashboard_layout.py around line 473, make the `set_dashboard_size` reply for `size_type="range"` state the resulting min and max bounds after the change, including bounds that weren't sent and kept their old values. The fixed-size reply already shows both sides for the same reason. Add or update a test that asserts the range reply contains the final bounds.
- In src/tableau_local_mcp/tools/worksheets_combo.py around line 179, name the measure (or side) each mark-type note belongs to, so two measures with the same renamed mark type (e.g. Density twice) no longer produce two identical notes. Add or update a test for that case.
- In src/tableau_local_mcp/tools/dashboards.py around line 274, change the note "Title saved, but not shown" to "Title set, but not shown" (matching `_TITLE_NOT_SHOWN` in `modify_dashboard`), so no reply outside `tableau_save_workbook` says "saved". Update any test that asserts the old wording.

**Changes**:

applied
applied
applied
applied

## Round 2 — 2026-12-27

**Findings**:

src/tableau_local_mcp/tools/dashboard_layout.py:474 — low — The range reply of `set_dashboard_size` only repeats what the caller sent. Lines 467–472 drop every bound that wasn't given, so the "final bounds" are always exactly the inputs (e.g. `range: max_height 1000.`). That breaks the architecture rule that a reply "never repeats inputs". The round-1 fix assumed that bounds not sent keep their old values, and the code shows they don't. The range reply should be `Set size of 'Dash' to range.`, and the docstring and the `set_dashboard_size-range_final_bounds` ReplyCase should change to match.

**Decisions**:

tasks

- In src/tableau_local_mcp/tools/dashboard_layout.py around line 474, revert the `set_dashboard_size` range reply to `Set size of '<dashboard>' to range.` without listing bounds. Lines 467–472 drop any bound that wasn't sent, so the listed bounds would only repeat the inputs, and the architecture rule says a reply never repeats inputs. Update the function docstring to match, and change the `set_dashboard_size-range_final_bounds` ReplyCase (rename it if needed) so it asserts the short range reply instead of the bounds.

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
