# Summary: legends and filter cards need their worksheet on the dashboard; a blank doesn't squeeze them (#250)

## Problem

Tableau reports no error in two cases, but the dashboard comes out wrong:

1. A legend or filter card whose worksheet has no zone on the same dashboard is never shown.
2. An unsized `blank` in a column is written fixed at the whole remaining height. The legends and filter cards beside it shrink to about one and a half entries.

## Goals (from the issue)

1. `tableau_build_layout_tree` and `tableau_add_dashboard_filter` refuse a legend or filter card whose
   worksheet has no zone on that dashboard. The message names the worksheet and says to place it
   on the dashboard first. Any zone in the same layout counts: later in the tree, or in a nested
   container. A hidden worksheet zone counts too. Stories follow the same rule. An encoding or
   filter error comes before this refusal.
2. When the last zone of a worksheet leaves a dashboard (`tableau_modify_dashboard` with
   `remove_zone_id`), its legends and filter cards on that dashboard go too, and the reply names
   them. A worksheet placed twice keeps them until its last zone goes. When one call both adds
   and removes, the legends and cards are judged after both changes.
3. An unsized blank takes only the room that is left. Legends and filter cards keep their full height.
4. `tableau_check_workbook` reports a legend or filter card whose worksheet isn't on the
   dashboard as a "problem". It checks the dashboard's own zones only, not the device layouts.

Existing files are not repaired: blanks already fixed at the full height stay as they are, and a
legend that was already orphaned is only reported by the check.

## Design changes (KISS)

- **No new module.** The list of sheets on a board already exists: `dashboard_sizing._sheets_in`.
  `dashboard_xml.py` gets one tuple and one helper:
  - `_SHEET_CONTROLS = ("filter", "color-legend", "size-legend", "shape-legend")`: the zone kinds
    (`_zone_kind` words) that belong to a worksheet.
  - `_refuse_off_board(db, sheet)`: raises `ToolFailure` when `sheet` has no worksheet zone among
    the board's own zones.
- **Add tool:** `tableau_add_dashboard_filter` calls the helper for its one sheet, right after the
  legend or filter check. It checks that sheet only, so an orphan already in the file never blocks
  an unrelated legend.
- **Layout tree:** once the whole tree is built, `_build_layout` runs the helper for every control
  zone of the new layout. No tree paths are recorded.
- **Clean-up on removal:** `tableau_modify_dashboard` notes the sheets on the board, removes the
  target as today, and then removes the legends and cards of the sheets that are no longer there,
  with a second `_remove_zones` call (which repairs the containers). Only the board's own zones are
  touched; device layouts stay as they are, just as `remove_zone_id` leaves them today.
- **Blank rule, in `dashboard_sizing._plan`:** a column can hold content (an unsized text, title,
  filter, parameter control or legend) but no free child with a sheet. In that case the last free
  child of kind `blank` becomes the child that fills the rest (`kept_free`) and gets no
  `is-fixed` / `fixed-size`. The layout tree and the add tools both plan through `_plan`, so one
  change covers both. Rows are unchanged. Other free children (image, web page, a container
  without a sheet) stay as they are.
- **Checker:** `checks/structure.zone_findings` adds one message per off-board control in the
  board's own zones. `checks/` still imports nothing from the package. The rule is checked against
  the raw `type-v2` (`filter`, `color`, `size`, `shape`); a worksheet zone is one with a name and
  `type-v2` missing or `visual`.
- **Import layers:** unchanged. `dashboard_build` already imports `dashboard_xml`, and
  `tools/dashboards.py` already imports `dashboard_sizing` and `dashboard_xml`.
- **Reverses a decision of #236:** a legend of a sheet that isn't on the dashboard is now refused.

## Files

Modified, source:
- `src/tableau_local_mcp/dashboard_sizing.py`: blank rule in `_plan`
- `src/tableau_local_mcp/dashboard_xml.py`: `_SHEET_CONTROLS`, `_refuse_off_board`
- `src/tableau_local_mcp/dashboard_build.py`: check after the build in `_build_layout`
- `src/tableau_local_mcp/tools/dashboard_objects.py`: refusal in `tableau_add_dashboard_filter`, field description
- `src/tableau_local_mcp/tools/dashboard_tree.py`: `layout_tree` description
- `src/tableau_local_mcp/tools/dashboards.py`: clean-up in `tableau_modify_dashboard`
- `src/tableau_local_mcp/checks/structure.py`: off-board finding

Created, tests:
- `tests/test_dashboard_sizing_blank.py`
- `tests/tools/test_dashboard_controls_on_board.py`
- `tests/tools/test_dashboard_controls_cleanup.py`
- `tests/checks/test_check_off_board.py`

Modified, tests (known; more may fail and are fixed in the step that causes them):
- `tests/test_dashboard_sizing_add.py` (`text_only_column_blank`)
- `tests/tools/test_dashboard_legend.py` (`test_sheet_not_on_the_dashboard_is_accepted`)
- `tests/tools/test_encoding_legends.py` (`test_another_sheets_legend_on_the_same_field_stays`)
- `tests/schema_cases/reply_cases_dashboards.py`, `tests/reply_snapshot.json`
- `tests/tool_snapshot.json`

Modified, docs:
- `README.md`, `docs/architecture/architecture.md`, `docs/workbook-structure.md`

## Steps

1. Blank rule in `_plan`.
2. Refuse an off-board legend or filter card (add tool and layout tree).
3. Remove the legends and cards of a sheet that left the dashboard (`tableau_modify_dashboard`).
4. Checker finding for off-board legends and filter cards.
5. Tool texts, snapshots and docs.
