# Issue #177: zone sizes inside dashboard containers

## Problem

Tableau ignores `w`/`h` of a zone inside a `layout-flow` container. Only two things set a size
there: `layout-strategy-id='distribute-evenly'` on the container, or
`is-fixed='true' fixed-size='<px>'` on the child. A free child fills the rest only if its sheet
can stretch in that direction (dashboard fit in `<window class='dashboard'><viewpoints>
<viewpoint name=S><zoom type=…/>`). The server writes neither, so charts asked for as halves come
out as 1/4 and 3/4.

The issue (#177, "Decisions" 1–11, "Scope", "Constraints") is the specification. These steps
implement it with the simplifications agreed in the plan review:

- one pure planner decides even / fixed pixels / free child / fits / notes for every tool;
- one writer sets and clears the three attributes, one function places the children's shares;
- `tableau_create_dashboard` (`vertical`, `horizontal`) builds its zones through the same layout
  builder as `tableau_build_layout_tree`, as a small internal tree;
- one removal function removes zones and repairs each affected container once;
- an unsized headline, title or filter in a column (a "content" child) counts as 0 px for
  `fixed-size`, and as one nominal height (`_CONTENT_PX`) only for its `w`/`h` share.

## Vocabulary used in all steps

- **direction**: `horz` (sizes along the width) or `vert` (along the height) of a container.
- **content child**: in a `vert` container, a `text`, `title` or `filter` child without a size.
  It keeps its content height, gets no size attributes and is not free.
- **free child**: a child that is neither fixed nor content. The **kept free** child fills the
  rest; it is the one whose sheets get a fit when it shares the container with a non-free child.
- **even container**: `layout-strategy-id='distribute-evenly'`; children carry no `is-fixed`.
- **legacy container**: a flow container with neither `distribute-evenly` nor a fixed child
  (written by older versions of this server); decision 7 treats it as even.
- **reference size**: the pixel size used for every computed value (decision 5).

## Architectural / design changes

1. **New core module `dashboard_sizing.py`** (layer `field_refs | dashboard_sizing`, i.e. below
   `dashboard_xml` and above `xml_order`, as the issue's constraints require). It imports only
   `dashboard_fits`, `xml_order` (`_zone_kind`), `replies` (`_count`) and
   `lxml`/`mcp_coder_utils`.
   It holds:
   - `Size`, `Child`, `Plan` dataclasses and `_parse_size`;
   - the pure planner: `_free_runs` (adjacent free children that go into an inner even
     container) and `_plan` (decisions 1–4);
   - `_reference_size` (decision 5) and `_child_boxes` (pixels → `x/y/w/h` shares, shares of
     the whole dashboard);
   - XML writers: `_write_sizes` (set/clear `layout-strategy-id`, `is-fixed`, `fixed-size`),
     `_move_zone` (a zone's new box, descendants scaled along);
   - fits: `_add_viewpoint` (moved from `dashboard_xml.py`, now returns the viewpoint),
     `_write_zoom` (the `<zoom>` part of `_set_zoom`, moved from `tools/worksheets_manage.py`),
     `_apply_fits` (decision 3, combined needs, merge with an existing zoom);
   - `_remove_zones` and `_repair_container` (decision 8) and `_resize_note` (decision 6).
2. **New core module `dashboard_build.py`** (layer `field_reading | dashboard_build`, above
   `dashboard_xml` and `worksheet_xml`): the layout-tree builder moved out of
   `tools/dashboard_tree.py`, so `tools/dashboards.py` can reuse it (tool modules can't import
   each other). It knows an internal `title` node that only `tableau_create_dashboard` passes.
3. **`dashboard_xml._remove_filter_zones`** removes through `_remove_zones`, so the three filter
   tools repair containers without any change of their own.
4. **`dashboard_layout_xml.Zone`** gets `even` and `fixed`; `_zone_line` and
   `describe/markdown_sheets._zone_text` print `even` on a container's line and `fixed 200px`
   on a child's line (decision 10).
5. **API of `tableau_build_layout_tree`**: a child of a container takes `size` (`'200px'`,
   `'20%'`); `x/y/w/h` are accepted only on the root (decision 11).
6. `.importlinter` and `docs/architecture/architecture.md` list both new modules and their
   import rules.

Behaviour of `tableau_add_dashboard_object`, `tableau_add_dashboard_filter`,
`tableau_add_dashboard_container` and `add_worksheet` of `tableau_modify_dashboard` stays as it
is. Dashboards saved earlier are not repaired.

## Files

Created:

- `src/tableau_local_mcp/dashboard_sizing.py`
- `src/tableau_local_mcp/dashboard_build.py`
- `tests/test_dashboard_sizing.py` (planner, reference size, boxes)
- `tests/test_dashboard_sizing_xml.py` (writers, fits, removal and repair)
- `tests/tools/test_dashboard_tree_sizes.py`
- `tests/tools/test_dashboard_container_sizes.py` (create, set layout, resize, removals)

Modified:

- `src/tableau_local_mcp/dashboard_xml.py` (`_add_viewpoint` moves out, `_remove_filter_zones`)
- `src/tableau_local_mcp/dashboard_layout_xml.py` (`Zone`, `_read_dashboard`, `_zone_line`)
- `src/tableau_local_mcp/describe/markdown_sheets.py` (`_zone_text`)
- `src/tableau_local_mcp/tools/dashboard_tree.py` (thin tool over `dashboard_build`)
- `src/tableau_local_mcp/tools/dashboards.py` (create, modify: remove and resize)
- `src/tableau_local_mcp/tools/dashboard_layout.py` (set layout, set size)
- `src/tableau_local_mcp/tools/worksheets_manage.py` (`_set_zoom`, `tableau_remove_worksheet`)
- `.importlinter`, `docs/architecture/architecture.md`, `README.md`
- tests: `tests/tools/test_dashboard_tree.py`, `test_dashboard_zones.py`,
  `test_dashboard_bounds.py`, `test_dashboard_sheet_zones.py`, `test_dashboard_layout.py`,
  `test_dashboards.py`, `tests/test_dashboard_layout_xml.py`, `tests/test_dashboard_xml.py`,
  `tests/describe/test_describe_markdown_sheets.py`,
  `tests/schema_cases/cases_dashboards.py`, `tests/schema_cases/reply_cases_dashboards.py`,
  `tests/reply_snapshot.json`, `tests/tool_snapshot.json`, `tests/test_mcp_client.py`
  (`TOOL_LIST_LIMIT`, only if the new description needs it)

## Steps

1. Planner in `dashboard_sizing.py` (pure functions) and the new import layer.
2. XML writers and fits in `dashboard_sizing.py`; `_add_viewpoint` and the zoom writer move there.
3. Replies: `even` / `fixed 200px` in zone lines and in the workbook description.
4. Move the layout-tree builder to `dashboard_build.py` (no behaviour change).
5. `tableau_build_layout_tree`: `size`, even containers, inner containers, fits, notes.
6. `tableau_create_dashboard` `vertical` / `horizontal` through the builder.
7. `tableau_set_dashboard_layout` on a child of a container (decision 7).
8. Resize notes (decision 6).
9. Removals: `_remove_zones` and the repair (decision 8) in all removing tools.

Before the merge (manual, not a step): `/tableau_ui_test 177`, cases DASH-01, DASH-02, DASH-06,
DASH-07, for `tableau_build_layout_tree` and `tableau_create_dashboard`.
