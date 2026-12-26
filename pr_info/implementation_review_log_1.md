# review-implementation review log 1

## Round 1 — 2026-12-26

**Findings**:

src/tableau_local_mcp/worksheet_xml.py:131 — medium — `_add_dependencies` names the dependency column `[internal_name]`, but `_resolve_field_full` strips " (Custom SQL Query)" from that name. For such a field the column copied at line 133 keeps its real name, so the membership check never matches. Each call then adds another copy of the column, and the `<column-instance column=…>` points to a column that doesn't exist. This was harmless when only `tableau_create_worksheet` called it once per sheet. Now encodings, filters, sorts, modify and reorder call it again and again on existing sheets, so the copies pile up. Fix: use `info["column_elem"].get("name")` as the column name (analytical, not probed).

src/tableau_local_mcp/worksheet_xml.py:133 — medium — `_add_dependencies` copies `column_elem` as it is. `_resolve_field_full` also matches the raw connection columns (`<relation><columns><column name='Region' ordinal=…>`, no brackets, no role or type). For a field that has no `<column>` at datasource level, a raw column copy lands in `<datasource-dependencies>`, and the name check never matches it, so it is copied again on every call. Fix: write a clean `<column datatype name=[…] role type>` when the column has no `role` (analytical).

src/tableau_local_mcp/tools/encodings.py:121 — medium — `tableau_add_encoding` moved from `_find_column_in_ds`, which skips columns without a role, to `_resolve_field_full`, which doesn't. Raw connection columns that the tool used to reject as "not found" are now accepted and written through the copy described above. This is a regression from main. Fix: reject fields without a role, or fix `_add_dependencies`.

src/tableau_local_mcp/tools/worksheets_modify.py:105 — medium — the `mark_type` path of `tableau_modify_worksheet` still has its own mark logic. On a pane that has `<encodings>` or `<style>` but no `<mark>`, it appends `<mark>` at the end of the pane, which is invalid in the schema. With an empty `<panes>` it changes nothing and gives no error. It also changes only the first pane, while `tableau_set_mark_type` now uses `_first_pane` plus `_insert_after_last(pane, mark, ("view",))` on every pane. Fix: share one helper so the two tools behave the same.

src/tableau_local_mcp/tools/encodings.py:378 — low — `tableau_set_color_palette` with both `palette_name` and two or more `custom_colors` uses the first colour as the mark colour and silently drops the rest. The reply doesn't mention it. Fix: return an error for that combination, or say it in the reply.

**Decisions**:

tasks

- In src/tableau_local_mcp/worksheet_xml.py `_add_dependencies` (~line 131): take the dependency column name from `info["column_elem"].get("name")`, not `[internal_name]`, so the membership check matches fields whose name `_resolve_field_full` stripped of " (Custom SQL Query)". Add a test that calls it twice on such a field and finds exactly one `<column>` in `<datasource-dependencies>`, with the `<column-instance column=...>` pointing at that column's real name.
- In src/tableau_local_mcp/worksheet_xml.py `_add_dependencies` (~line 133): when `column_elem` has no `role` (a raw `<relation><columns><column>` match), don't copy it. Write a clean `<column datatype=... name='[...]' role=... type=...>` instead, with a bracketed name, so the membership check matches on later calls. Add a test that calls it twice on a field that exists only as a raw connection column and checks that the output is a single valid dependency column.
- In src/tableau_local_mcp/tools/encodings.py `tableau_add_encoding` (~line 121): make sure raw connection columns (no role) either go through the clean dependency path from the previous task, or are rejected as before with the 'not found' error. Add a test for this case so it no longer differs from main without anyone deciding it should.
- In src/tableau_local_mcp/tools/worksheets_modify.py (~line 105): replace the separate mark logic on the `mark_type` path of `tableau_modify_worksheet` with the helper `tableau_set_mark_type` uses (`_first_pane` plus `_insert_after_last(pane, mark, ("view",))` on every pane), so `<mark>` lands where the schema allows it and an empty `<panes>` is handled like in `tableau_set_mark_type`. Add tests for a pane that has `<encodings>`/`<style>` but no `<mark>`, and for an empty `<panes>`.
- In src/tableau_local_mcp/tools/encodings.py `tableau_set_color_palette` (~line 378): return an error when `palette_name` comes with two or more `custom_colors`, instead of silently dropping every colour after the first. Add a test for that combination.

**Changes**:

applied
applied
applied
applied
applied
applied

## Round 2 — 2026-12-26

**Findings**:

`src/tableau_local_mcp/tools/sorts.py:101` — medium — `tableau_add_sort` still builds its field ref by hand (`none:…:nk` for every dimension, `sum:…:qk` for every measure) and passes that to `_resolve_field_full`. A calculated measure gets `sum:` instead of `usr:`, and an ordinal field such as Order Date gets `:nk` instead of the `:ok` that shelves and encodings now use. This is the same bug the issue fixed in `tableau_add_encoding`. The sort's `column` then doesn't match the field on the shelf, so Tableau doesn't apply the sort, and the new `_add_dependencies` call adds a column-instance that nothing uses. Fix: resolve the bare field name with `_resolve_field_full` and its defaults (analytical, not probed).
`src/tableau_local_mcp/tools/worksheets_modify.py:221` — low — `_shelf_ref` writes the dependency of the base field (`parts[-3:]`), not the instance the shelf uses. A table-calc ref such as `[pcto:sum:Amount:qk]` gets a `[sum:Amount:qk]` instance. A date prefix that `_PREFIX_TO_DERIVATION` lacks (`tqr`, `tdy`, `dy`, `wk`) gets `derivation='None'` under a name that says otherwise. This only happens for qualified refs that are not already in the view's dependencies (analytical).
`src/tableau_local_mcp/tools/tooltips.py:268` — low — `tableau_set_tooltip` now looks for an existing `<customized-tooltip>` only in the first pane; the old code searched the whole sheet. On a sheet whose tooltip is in another pane (e.g. a combo chart's measure pane), the old tooltip stays, a second one is added to pane 0, and the reply says "Added new" instead of "Replaced existing".
`src/tableau_local_mcp/tools/worksheets_modify.py:121` — low — `tableau_modify_worksheet` with a non-empty `title` writes `<layout-options><title>` but doesn't undo `hide_title`. `tableau_set_worksheet_title` calls `_show_title` for that, so after a hidden title the same request gives different results in the two tools.

**Decisions**:

tasks

- In src/tableau_local_mcp/tools/sorts.py `tableau_add_sort` (~line 101): stop building the field ref by hand (`none:…:nk` / `sum:…:qk`). Resolve the bare field name with `_resolve_field_full` and its defaults, the way `tableau_add_encoding` and the shelves do: `usr:` for calculated measures, `:ok` for ordinal fields such as dates. Then the sort's `column` and its `_add_dependencies` column-instance match the field on the shelf. Add tests for a calculated measure and for an ordinal date field, and assert that the sort column equals the shelf ref.
- In src/tableau_local_mcp/tools/worksheets_modify.py `_shelf_ref` (~line 221): write the dependency for the instance the shelf actually uses, not the base field from `parts[-3:]`. A table-calc ref such as `[pcto:sum:Amount:qk]` must get its own matching column-instance. For a date prefix that `_PREFIX_TO_DERIVATION` lacks (`tqr`, `tdy`, `dy`, `wk`), add the mapping or reject the ref, but never write `derivation='None'` under a prefixed name. Add tests for a table-calc ref and for one of the missing date prefixes.
- In src/tableau_local_mcp/tools/tooltips.py `tableau_set_tooltip` (~line 268): look for an existing `<customized-tooltip>` in every pane of the sheet, not just the first. Replace it where it is, and report "Replaced existing". Add a test with a two-pane sheet whose tooltip sits in the second pane: after the call there is exactly one tooltip, and the reply says it was replaced.
- In src/tableau_local_mcp/tools/worksheets_modify.py `tableau_modify_worksheet` (~line 121): when a non-empty `title` is set, call `_show_title`, as `tableau_set_worksheet_title` does, so a title hidden earlier becomes visible again and the two tools give the same result. Add a test that hides a title, then sets one through `tableau_modify_worksheet`, and checks that it is shown.

**Changes**:

applied
applied
applied
applied
applied

## Round 3 — 2026-12-26

**Findings**:

src/tableau_local_mcp/tools/encodings.py:129 — medium — `tableau_add_encoding` drops an explicit `aggregation` on a dimension without saying so. For example, `countd` on Customer writes a `none:…:nk` ref and still reports success. The issue's rule that unknown aggregations must not be silently replaced applies here too: either apply the aggregation (e.g. `ctd:…:qk`) or return an error.

**Decisions**:

dismiss

**Changes**:

dismiss
