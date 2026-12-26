# Summary — #131: dashboard tools mistake a sheet's filter cards for the sheet

## Problem

Three places pick dashboard zones by `name` only. Filter cards and legends carry the
worksheet's name too (`<zone type-v2='filter' name='Sheet 1' param='…'>`), so:

- `_hide_title` (via `tableau_set_worksheet_title` with `hide_title=True`) sets
  `show-title='false'` on the filter card as well.
- `_show_title` (via `tableau_set_worksheet_title` or `title` in
  `tableau_modify_worksheet`) removes a `show-title='false'` that the filter card had on
  purpose.
- `zone_name` in `tableau_set_dashboard_layout` takes the first zone with that name, which
  can be the filter card.

## Fix in one sentence

A zone *shows the sheet* when its `name` is the worksheet and its kind is `worksheet`, i.e.
no kind at all or the kind `visual`. Title changes touch only those zones, and the
`zone_name` lookup tries them first.

## Architectural / design changes

- **New shared helper `_zone_kind(zone) -> str` in `xml_helpers.py`** (plus the mapping
  `_ZONE_KINDS`). It reads the kind from `type-v2`, then `type`, then a prefixed attribute
  ending in `.type-v2` / `.type`, and returns the word the dashboard tools take
  (`"worksheet"` for a named zone without a kind or with kind `visual`).
  - It lives in `xml_helpers.py` because `.importlinter` puts `worksheet_xml`,
    `dashboard_xml` and `action_xml` in one layer that may not import each other; all
    of them may import `xml_helpers`.
  - It is a **byte-for-byte copy** of the helper on the #99 branch
    (`origin/99-tableau-analyze-visuals-describes-dashboards-wrongly-and-leaves-out-zone-ids-and-positions`).
    Whichever PR merges second then rebases without a real conflict, and the repo ends
    up with one definition of "zone kind", not two.
- **No new helper in `worksheet_xml.py`**: `_hide_title` and `_show_title` get one extra
  condition `_zone_kind(zone) == "worksheet"`. They keep iterating `root.iter("zone")`,
  so phone and tablet layouts (`<devicelayouts>`) stay included.
- **`tableau_set_dashboard_layout`**: for `zone_name`, the matches are stably sorted so
  zones of kind `worksheet` come first; with none, the first zone with the name is taken,
  as today. `zone_id` is unchanged.
- **Not changed**: `tableau_rename_worksheet` / `tableau_remove_worksheet` (they must keep
  handling all cards of the sheet), `tableau_list_dashboards` and `_dashboard_sheets`
  (#99 does those), tool descriptions and field descriptions (so
  `tests/tool_snapshot.json` stays unchanged), `docs/architecture/architecture.md` (it
  already describes `xml_helpers.py` as "shared XML lookups"; the #99 branch edits that
  file). Files already damaged by the bug are not repaired.

## Files

| File | Change |
|---|---|
| `src/tableau_local_mcp/xml_helpers.py` | modify: add `_ZONE_KINDS`, `_zone_kind` |
| `src/tableau_local_mcp/worksheet_xml.py` | modify: `_hide_title`, `_show_title` (code + docstrings) |
| `src/tableau_local_mcp/tools/worksheets_manage.py` | modify: docstring of `tableau_set_worksheet_title` only |
| `src/tableau_local_mcp/tools/dashboard_layout.py` | modify: `zone_name` lookup and docstring of `tableau_set_dashboard_layout` |
| `tests/test_xml_helpers.py` | modify: add `test_zone_kind` |
| `tests/tools/test_dashboard_sheet_zones.py` | create: title and layout tests on a sheet zone plus its filter card |

`tests/tools/test_dashboard_layout.py` (599 lines) and `test_dashboard_bounds.py` (582)
are at the 600-line limit, hence the new test file.

## Steps

1. `_zone_kind` helper in `xml_helpers.py` with its test.
2. `_hide_title` / `_show_title` change only the zones showing the sheet; new test file
   with the title tests.
3. `zone_name` in `tableau_set_dashboard_layout` finds the sheet's zone first; layout
   tests in the same new file.
