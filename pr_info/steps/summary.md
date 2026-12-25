# Summary: dashboard tools do what they report, or return an error (#64)

## Goal

The dashboard tools in `tools/dashboards.py` and `tools/dashboard_layout.py` write XML that
Tableau's schema (26.1–26.3) accepts and that does what the reply says, or they return `Error …`.
Dashboard actions are out of scope (#77).

## Design

### Built on the existing copy-on-edit model

Modifying tools already edit a deep copy and store it in `_workbook_cache` only on success. So a tool
may stop with an error halfway (including from deep inside a recursion) and the cached workbook is
unchanged. No separate validation passes are added. Helpers raise `ValueError` with a readable message;
tools return `f"Error: {e}"` for it.

### Schema order: one generic helper

- `xml_helpers._insert_in_order(parent, tag, order)`: create `tag` and insert it after the last child
  whose tag comes at the same or an earlier place in `order`. Unknown tags are appended.
- `_insert_in_ds_order(ds, tag)` becomes a one-line wrapper around it.
- New order lists in `xml_helpers.py`, taken from the XSD:
  - `_WORKBOOK_ORDER` (`WorkbookFile-CT`): used for `<dashboards>`, and by #77 for `<actions>`;
  - `_DASHBOARD_ORDER` (`DashboardDoc-G`): `layout-options`, `repository-location`, `style`, `size`,
    `datasources`, `datasource-dependencies`, `zones`, `devicelayouts`, `simple-id`.

### New core module `dashboard_xml.py`

Dashboard helpers shared by `dashboards.py`, `dashboard_layout.py` and, later, #77. Tool modules don't
import each other, and both tool modules are close to the 600-line limit, so the helpers live here.
The module imports only `lxml` and `xml_helpers`.

| Helper | Purpose |
|---|---|
| `_find_dashboard(root, name)` | dashboard element, or `None` |
| `_dashboard_zones(db)` | `dashboard/zones` (never `devicelayouts`), created in schema order |
| `_dashboard_size(db)` | `dashboard/size`, created in schema order |
| `_add_zone(parent, zones, x, y, w, h, attrs)` | append a zone with the next unique id (nested zones included) and its position |
| `_set_fixed_size(size, width, height)` | `sizing-mode="fixed"`; a missing dimension keeps its current fixed value, else `ValueError` |
| `_add_formatted_text(parent, text, font_size, font_color)` | `<formatted-text>` with `<run>`s; `<b>`/`<i>` become `bold`/`italic="true"`; checks font size and colour |
| `_check_color(value)` | `#RRGGBB`, else `ValueError` |
| `_set_dashboard_title(db, text, font_size, font_color)` | `layout-options/title/formatted-text` as the first child; removes a stray `<title>` |
| `_add_viewpoint(root, dashboard_name, sheet)` | `<viewpoint>` in the dashboard window, if there is a window |
| `_quick_filter_param(root, ws, field_name)` | the `column` of the worksheet filter on the field, else `ValueError` naming `tableau_add_worksheet_filter` |

Layering: `dashboard_xml` sits beside `workbook_io`, above `xml_helpers`
(`.importlinter`: `workbook_io | dashboard_xml`).

### Target XML (from the issue)

- Title: `<layout-options><title><formatted-text><run>`, first child of the dashboard.
- Size: `<size … sizing-mode="fixed|automatic|range"/>`; range bounds are optional, and only the given ones are written.
- Container: `type-v2="layout-flow" param="horz|vert"`.
- Text: `<run bold="true">` / `italic="true"`; background: `<zone-style><format attr="background-color" value="#…"/></zone-style>`, last in the zone.
- Blank: `type-v2="empty"`; web: `type-v2="web" url="…"`; image: `type-v2="bitmap" param="…" image-file-url="…"`.
- Filter: `name="<worksheet>" type-v2="filter" param="<the worksheet filter's column>"`.
- Worksheet zone: `name` without `type-v2`.

### Behaviour decisions (from the issue plus the discussion)

- `layout` of `tableau_create_dashboard` is case-insensitive; an unknown layout is an error.
- A new size (`modify_dashboard`, `set_dashboard_size` fixed) always yields a fixed size. A missing
  dimension keeps its current fixed value; automatic or range dashboards have none, so they need both.
- Range: at least one bound, min ≤ max, bounds not given are removed; the reply names only the given ones.
- `font_size` must be a whole number (`"12"`); colours must be `#RRGGBB`.
- `image` and `web` need `url`.
- `set_dashboard_layout`: exactly one of `zone_id` and `zone_name`.
- `modify_dashboard`: a zone to remove that doesn't exist is an error.
- Object type `title`: writes `layout-options` plus a title zone; error if a title zone exists.
- Layout tree: node types `vert`, `horz`, `worksheet`, `filter` (`worksheet` + `field`), `text`, `blank`;
  anything else is an error. The root fills the dashboard, children split their parent evenly, and given
  x/y/w/h win.
- Newly placed worksheets get a viewpoint.
- `tableau_analyze_visuals` reads `url` / `image-file-url` for `bitmap` and `web` zones.

## Tests

- One test (or parametrised case) per bug, failing before the fix.
- Each runs the tools on `sheet_workbook` (26.x), asserts `schema_errors(path) == []` and checks the
  attribute values, because the schema accepts any attribute on `<zone>`.
- New fixture `dashboard_workbook` in `tests/tools/conftest.py`: Sheet 1 on dashboard "D".
- `tests/tool_snapshot.json` stays unchanged.

## Files

Create:

- `src/tableau_local_mcp/dashboard_xml.py`
- `tests/tools/conftest.py`
- `tests/tools/test_dashboard_layout.py` (tests for `dashboard_layout.py`, including the layout tree)
- `tests/tools/test_analysis_visuals.py`

Modify:

- `src/tableau_local_mcp/xml_helpers.py`
- `src/tableau_local_mcp/tools/dashboards.py`
- `src/tableau_local_mcp/tools/dashboard_layout.py`
- `src/tableau_local_mcp/tools/analysis_visuals.py`
- `.importlinter`
- `docs/architecture/architecture.md`
- `tests/tools/test_dashboards.py` (tests for `dashboards.py`, including the `modify_dashboard` cases)

Only if `dashboard_layout.py` ends up above 600 lines (step 14): create
`src/tableau_local_mcp/tools/dashboard_tree.py` and `tests/tools/test_dashboard_tree.py` (the tree tests move
there from `tests/tools/test_dashboard_layout.py`), and change `server.py`, `tests/test_failed_calls.py` and
`tests/test_name_lookups.py`.

## Steps

1. Schema-order helper; `<dashboards>` placement; empty `<dashboards>` removed
2. `dashboard_xml.py`: find dashboard, zones, size, add zone — used by all tools
3. Unknown `layout` in `tableau_create_dashboard`
4. Zone lookups: missing zone in `modify_dashboard`, id + name in `set_dashboard_layout`
5. Fixed size
6. Range size
7. Formatted text: bold/italic, font size and colour
8. Dashboard title
9. Object types and background
10. `tableau_analyze_visuals` reads image and web zones
11. Container direction
12. Viewpoints for newly placed worksheets
13. Quick filter
14. Layout tree
