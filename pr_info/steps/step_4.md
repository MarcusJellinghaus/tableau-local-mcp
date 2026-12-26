# Step 4: `tableau_analyze_visuals` — lookups, name matching, routing, texts

## LLM prompt

Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_4.md` (issue #99). Write the
tests first, then the code, and make all checks pass. One commit.

## WHERE

`src/tableau_local_mcp/tools/analysis_visuals.py`

## WHAT

```python
def _match(elems: list[etree._Element], name: str) -> list[etree._Element]:
    """Elements named name: exact matches if any, else stripped case-insensitive ones."""
```

- Remove `_analyze_dashboard` and the old dashboard part of `_format_visual_analysis`.
- `_format_visual_analysis(analysis)`:
  - prints `## Worksheets (n)` and the worksheets only when `"worksheets" in analysis`
  - prints `## Dashboards (n)` followed by the strings in `analysis["dashboards"]` (zone blocks
    or overview lines), then, when `analysis.get("overview")`, the hint
    `Call again with dashboard_name to list a dashboard's zones with ids and positions.`
  - actions as today (only when present)

## ALGORITHM

```
worksheets = root.findall("./worksheets/worksheet"); dashboards = root.findall("./dashboards/dashboard")
sel_ws = _match(worksheets, ws_name) if ws_name else worksheets   # empty -> "Error: Worksheet '…' not found. Available: …"
sel_db = _match(dashboards, db_name) if db_name else dashboards   # empty -> "Error: Dashboard '…' not found. Available: …"
if not ws_name and not db_name: worksheets + overview lines (+ overview=True) + actions
else: worksheets only if ws_name; zone blocks only if db_name; no actions
```

`_match`: `exact = [e for e in elems if e.get("name") == name]`; return `exact` or
`[e for e in elems if e.get("name", "").strip().lower() == name.lower()]`.

## HOW

- Import `_read_dashboard`, `_format_zone_block`, `_format_dashboard_overview` from
  `tableau_local_mcp.dashboard_xml`.
- Zone block per selected dashboard: `_format_zone_block(_read_dashboard(root, db))`; overview:
  `_format_dashboard_overview(_read_dashboard(root, db))`.
- New texts, short (they count towards `TOOL_LIST_LIMIT` in `tests/test_mcp_client.py`, about
  900 characters free; don't raise the limit):
  - docstring free text: without a name, worksheets (shelves, marks, encodings, filters,
    sorts, datasources), one line per dashboard and the workbook's actions; with
    `dashboard_name`, that dashboard's zones as `id kind name x,y w×h`, ids usable in
    `tableau_set_dashboard_layout` and `tableau_modify_dashboard`; with `worksheet_name`, only
    that worksheet; names narrow the reply and drop actions. Keep `Args:` / `Returns:`.
  - `worksheet_name`: "Show only this worksheet. If omitted, all worksheets, unless
    dashboard_name is given."
  - `dashboard_name`: "Show this dashboard's or story's zones with ids and positions. If
    omitted, one line per dashboard, unless worksheet_name is given."
- `tests/tool_snapshot.json` stays unchanged.

## DATA

`str` reply; errors stay `Error: …` text with the available names.

## TESTS

`tests/tools/test_dashboard_zones.py`, one hand-written `.twb` (through `write_twb`) with
datasource, `Parameters` datasource, two worksheets and:

- dashboard `D` (fixed 1200×900): container holding a title (text in `<layout-options>`), a
  worksheet, a text zone; a filter zone before its sheet; a parameter control; a legend; an
  unknown kind; a zone with the older `type`; a hidden zone; a Phone `devicelayout` with zones of
  its own
- dashboard `Auto` without `<size>`; dashboard `Range` with `500-1000 × any`
- a story (`type='storyboard'`) whose story point holds a nested `<worksheet>` and `<dashboard>`

Tests:

- `dashboard_name='D'`: the `## Dashboards` section equals the expected zone block exactly; no
  `## Worksheets`, no `## Actions`
- an id from that reply works in `tableau_set_dashboard_layout` (✅, the zone moved)
- `worksheet_name` alone: that worksheet only, no `## Dashboards`, no actions
- both names: both, no actions
- no name: worksheet count and overview lines count only direct children (story nested sheets
  not counted), story marked, `automatic` and range sizes, the hint, actions present
- `dashboard_name=<story name>`: the reply holds the story's own zone block, and its header
  starts with `<story name> (story) `
- `'d'` finds `D`; a workbook name with outer spaces (`' Spaced '`) is found by `'Spaced'`;
  an exact match wins over a case-insensitive one (`Sales` and `sales`, called `sales`); two
  case-insensitive matches are both shown (called `SALES`)
- unknown names: `Error: … not found. Available: …`

Change `tests/tools/test_analysis_visuals.py::test_image_and_web_zones_show_their_urls`: assert
lines `image https://example.com/logo.png` and `web https://example.com/page` in the zone block
instead of the old headings.

Slow or integration tests: `tests/test_mcp_client.py::test_tool_list_size_budget` (tool-list size).
