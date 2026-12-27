# Summary – #197: Filter box stays on a dashboard after its worksheet filter was removed

## Problem

`tableau_remove_worksheet_filter` removes a worksheet filter together with its filter card
in the sheet's window and its `<slices>` entry, but leaves the dashboard filter zones
(`<zone type-v2='filter' name='<sheet>' param='<filter column>'>`) behind. The same happens
when `tableau_add_worksheet_filter` or `tableau_add_relative_date_filter` replaces a filter
with one that has another column reference on the same field (e.g. `none:Order Date:ok` ↔
`none:Order Date:qk`). Orphaned zones in a phone layout also make
`tableau_remove_calculated_field` refuse ("filter card in the phone layout: no tool can
change it").

## Goal

Removing or replacing a filter leaves no filter zone without its filter on any dashboard or
story (device layouts and nested containers included), and the reply names where zones were
removed:

```
Removed 1 filter from 'Sheet 1'. Also removed: filter card from dashboard 'Dash'.
Replaced filter none:Order Date:ok on 'Sheet 1'. Also removed: filter card from dashboard 'Dash'.
```

## Decisions carried over from the issue

- A zone is removed only when **all three** match: `_zone_kind(zone) == "filter"`, its `name`
  is the sheet, its `param` is the **stored** filter's `column` (never the caller's input).
- Every matching zone goes (a dashboard can hold two for one filter); all zones of a
  dashboard are searched, `<devicelayouts>` and nested containers included; stories too.
- Replacement with the **same** reference keeps the zone; another reference removes it.
- Other sheets' zones on the same field stay; zones of another derivation of the same field
  (`yr:` vs `none:`) stay.
- No refusal; containers left empty stay; zones already orphaned in a file are not repaired;
  no new check rule in `tests/workbook_check.py`.
- Reply: the existing `_also("removed", …)` form; each dashboard or story once, labelled
  `dashboard '<name>'` or `story '<name>'`, at most 10 names, then `N more`.

## Architectural / design changes

KISS: no new module, no new import rule, no change to any tool description (so
`tests/tool_snapshot.json` and `TOOL_LIST_LIMIT` are untouched).

1. **Make room (refactor, no behaviour change).** `tools/filters_worksheet.py` has 596 lines.
   `_pick_datasource` (a plain datasource lookup, ~35 lines) moves verbatim to the core
   module `xml_helpers.py`. It is *not* merged with `xml_helpers._find_datasource`: that one
   matches case-insensitively, treats `""` differently and has other messages.
2. **Two new helpers in `dashboard_xml.py`** (dashboard-zone logic belongs there; it may
   import `_zone_kind` from `xml_order`):
   - `_remove_filter_zones(root, ws_name, column) -> list[str]` removes the matching filter
     zones anywhere in the workbook and returns one board label per removed zone.
   - `_filter_zones_note(labels) -> str` builds the item for `_also("removed", …)`.
3. **Wiring in `tools/filters_worksheet.py`.** `worksheet_xml` and `dashboard_xml` can't import
   each other, so the tool calls `_remove_filter_zones` right beside each of the three
   existing `_remove_filter_box` calls and adds the note to its reply. Zone search follows
   the precedent of `tableau_remove_worksheet`: `root.iter("zone")` plus the zone's
   `<dashboard>` ancestor.

Import graph: unchanged (`tools` → `dashboard_xml`, `xml_helpers`, `replies`;
`dashboard_xml` → `xml_order`). `.importlinter` unchanged.

## Files

| File | Change | Step |
|------|--------|------|
| `src/tableau_local_mcp/xml_helpers.py` | gets `_pick_datasource` | 1 |
| `src/tableau_local_mcp/tools/filters_worksheet.py` | imports `_pick_datasource`; calls the zone helpers; replies | 1, 2, 3 |
| `src/tableau_local_mcp/dashboard_xml.py` | new `_remove_filter_zones`, `_filter_zones_note` | 2 |
| `tests/tools/test_filter_zones.py` | **new**: tool-level tests of the issue's cases | 2, 3 |
| `tests/schema_cases/reply_cases_filters.py` | new reply cases | 2, 3 |
| `tests/reply_snapshot.json` | new lines for the new reply cases | 2, 3 |
| `docs/architecture/architecture.md` | `xml_helpers` and `dashboard_xml` descriptions | 1, 2 |

Not changed: `.importlinter`, `tests/tool_snapshot.json`, `worksheet_xml.py`, tool
descriptions.

## After merge (not a code step)

Add `tableau_remove_worksheet_filter`, `tableau_add_worksheet_filter` and
`tableau_add_relative_date_filter` to the scope list of #177 (tools that remove dashboard
zones), as #197 requires.

## Steps

1. Move `_pick_datasource` to `xml_helpers.py` (refactor).
2. Remove dashboard filter zones in `tableau_remove_worksheet_filter` (helpers + tests).
3. Remove dashboard filter zones when the two add tools replace a filter with another
   reference (tests + wiring).
