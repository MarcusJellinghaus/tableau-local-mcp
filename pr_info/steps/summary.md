# Summary: #99 — `tableau_analyze_visuals` describes dashboards correctly, with zone ids and positions

## Goal

Dashboards are described as one line per zone: `id kind name x,y w×h`, nested by two spaces,
values as in the file. `worksheet_name` and `dashboard_name` really narrow the reply.
`tableau_create_dashboard` and `tableau_build_layout_tree` return the same zone lines, so every
id a caller needs is visible.

```
D 1200×900, zones id kind name x,y w×h (100000 = full width/height):
2 container 0,0 100000×100000
  3 title "My heading" 0,0 100000×6000
  4 worksheet Sheet 1 0,0 80000×100000
5 filter Region of Sheet 1 82000,8000 18000×92000
```

What `tableau_analyze_visuals` returns:

| Call | Reply |
|---|---|
| `dashboard_name` | Only that dashboard (or story) with its zones, no worksheets, no actions |
| `worksheet_name` | Only that worksheet (today's worksheet form), no dashboards, no actions |
| Both | Both, no actions |
| No name | Worksheets and actions as today; one overview line per dashboard, e.g. `Overview 1200×900, 31 zones, 12 sheets`, plus a hint that `dashboard_name` lists the zones |
| Unknown name | `Error: …` with the available names, as today |

## Architectural / design changes

1. **One kind function in `xml_helpers.py`: `_zone_kind(zone) -> str`.** It reads `type-v2`,
   then `type`, then a prefixed form (attribute name ending in `.type-v2` or `.type`) and returns
   the word the tools use (`worksheet`, `vert`, `horz`, `container`, `blank`, `image`, `filter`,
   `title`, `text`, `web`, `parameter`, `color-legend`, `size-legend`, `shape-legend`), any other
   raw value unchanged, and `?` for a zone with neither kind nor name. Callers only compare with
   `"worksheet"`: `tableau_list_dashboards`, `_dashboard_sheets` (`action_xml.py`) and the zone
   reader. It sits in `xml_helpers.py` because `dashboard_xml`, `action_xml` and
   `worksheet_xml` may not import each other (#131 can use it too).
2. **Zone reader in `dashboard_xml.py`, separate from the formatter.** `_read_dashboard(root, db)`
   returns plain data (`DashboardLayout` with a flat list of `Zone`, each with its depth), so
   `describe` (#14, #126) can reuse it. It reads only the dashboard's own `<zones>`, never those
   in `<devicelayouts>`, whose zones are only counted.
3. **Zone formatter in `dashboard_xml.py`.** `_format_zone_block(layout)` (header + one line per
   zone) and `_format_dashboard_overview(layout)` (one line). Used by three tools:
   `tableau_analyze_visuals`, `tableau_create_dashboard`, `tableau_build_layout_tree`.
4. **`tableau_analyze_visuals`** looks up sheets and dashboards only as direct children of
   `<worksheets>` / `<dashboards>` (stories hold nested ones), matches names exact-first, then
   stripped and case-insensitive, and routes the reply by the names given. `_analyze_dashboard`
   and the old dashboard Markdown are removed.
5. Import layers don't change: `tools` → `dashboard_xml` → `xml_helpers`, `action_xml` →
   `xml_helpers`.

## Decisions taken in this plan (beyond the issue's table)

- A story is a `<dashboard type='storyboard'>` in `<dashboards>`: it goes through the same code
  as a dashboard. The only addition is the marker ` (story)` after its name.
- Several case-insensitive matches: all of them are shown (no extra error path).
- Image and web zones show their URL in the name column (`url`, else `image-file-url`, else
  `param`).
- A title zone without text shows the literal `(dashboard name)`; title and text zones with text
  show it in double quotes.
- A filter or parameter reference whose column isn't found shows the raw `param`.
- `tableau_create_dashboard` keeps its other reply lines; only `**Zones created:** N` is replaced
  by the zone block.
- Hidden sheet title (`show-title='false'`) needs no code: the zone line never prints it.

## Files

Created:

- `tests/tools/test_dashboard_zones.py` — tool-level tests of #99 (steps 1, 4, 5)
- `tests/test_action_xml.py` — `_dashboard_sheets` (step 1)

Modified:

- `src/tableau_local_mcp/xml_helpers.py` — `_ZONE_KINDS`, `_zone_kind` (step 1)
- `src/tableau_local_mcp/action_xml.py` — `_dashboard_sheets` uses `_zone_kind` (step 1)
- `src/tableau_local_mcp/tools/dashboards.py` — `tableau_list_dashboards` uses `_zone_kind`
  (step 1); `tableau_create_dashboard` reply (step 5)
- `src/tableau_local_mcp/dashboard_xml.py` — `Zone`, `DashboardLayout`, `_read_dashboard`,
  `_size_text`, `_field_caption` (step 2); `_format_zone_block`, `_format_dashboard_overview`
  (step 3)
- `src/tableau_local_mcp/tools/analysis_visuals.py` — lookups, name matching, routing,
  docstring and field texts; `_analyze_dashboard` removed (step 4)
- `src/tableau_local_mcp/tools/dashboard_tree.py` — `tableau_build_layout_tree` reply (step 5)
- `docs/architecture/architecture.md` — `xml_helpers` line (step 1), `dashboard_xml` line (step 2)
- `tests/test_xml_helpers.py` — `_zone_kind` (step 1)
- `tests/test_dashboard_xml.py` — reader (step 2) and formatter (step 3)
- `tests/tools/test_analysis_visuals.py` — `test_image_and_web_zones_show_their_urls` (step 4)

Unchanged on purpose: `tests/tool_snapshot.json` (descriptions are not part of it), the add tools,
`tableau_modify_dashboard`, `TOOL_LIST_LIMIT` (the new texts must fit under it).

## Steps

1. `_zone_kind` in `xml_helpers.py`, used by `tableau_list_dashboards` and `_dashboard_sheets`
2. Zone reader in `dashboard_xml.py`
3. Zone formatter in `dashboard_xml.py`
4. `tableau_analyze_visuals`: lookups, name matching, routing, texts
5. Zone lines in the replies of `tableau_create_dashboard` and `tableau_build_layout_tree`
