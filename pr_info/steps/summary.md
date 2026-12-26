# Summary: #134 — `tableau_modify_dashboard` reports a title the dashboard doesn't show

## Problem

- `tableau_modify_dashboard` with `title` writes `<layout-options><title>` and replies
  `Title → 'Hello'`, even when the dashboard has no title zone. Tableau then shows no title.
- `tableau_add_dashboard_object` with `object_type="title"` and no (or empty) `text_content`
  replaces an existing title text with the dashboard's name, without saying so.

## Goal

- The reply matches what the dashboard shows. A non-empty title on a dashboard without a
  title zone gets a note instead of the `Title → '…'` line:

  ```
  Title set, but not shown: the dashboard has no title zone. Add one with tableau_add_dashboard_object (object_type "title") and give x/y/w/h where there is room.
  ```

- Adding the title zone keeps the existing title text and its formatting. `font_size` and
  `font_color` without text apply to the existing text. The dashboard's name is used only
  when there is no title text.

## Architectural / design changes

- **One new shared helper** in `dashboard_xml.py`: `_has_title_zone(db) -> bool`. It is
  true when a zone under the dashboard's own `<zones>` has `type-v2="title"`. Hidden zones
  count. Zones under `<devicelayouts>` (phone, tablet) don't. Both dashboard tools use it:
  - `tableau_modify_dashboard`: decides on the note.
  - `tableau_add_dashboard_object`: its existing "already has a title" check.
- **Kind of a zone:** #99 and #131 (both still open) define a shared zone-kind reader. If
  one of them is on main when this is implemented, `_has_title_zone` uses that reader.
  Otherwise it compares `type-v2`, as the code does today, and the later issue adapts.
- **Note, not an error:** the reply stays a success. Other changes in the same call are
  kept. The check runs in the title branch, which already comes after `remove_zone_id`, so
  a removal in the same call is taken into account.
- **No automatic title zone.** It could cover other zones.
- **No change** to `tableau_build_layout_tree`, to tool descriptions, or to
  `tests/tool_snapshot.json`.
- The title text handling in `tableau_add_dashboard_object` stays inline: it has one
  caller, so it gets no helper.

## Files

| Action | Path |
|---|---|
| Modify | `src/tableau_local_mcp/dashboard_xml.py` (add `_has_title_zone`) |
| Modify | `src/tableau_local_mcp/tools/dashboards.py` (note in `tableau_modify_dashboard`) |
| Modify | `src/tableau_local_mcp/tools/dashboard_layout.py` (keep title text; use the helper) |
| Create | `tests/tools/test_dashboard_title.py` (all new tests) |

`tests/tools/test_dashboard_layout.py` is at the size limit and gets no new tests.

## Steps

1. [step_1.md](./step_1.md): `_has_title_zone` and the note in `tableau_modify_dashboard`.
2. [step_2.md](./step_2.md): `tableau_add_dashboard_object` keeps the title text and uses
   `_has_title_zone`.
