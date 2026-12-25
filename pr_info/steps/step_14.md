# Step 14: layout tree

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_14.md`). Implement step 14 only:
> write the tests first and see them fail, then the code, then run the project's checks. One commit.

## Bugs fixed (`tableau_build_layout_tree`)

- `<zones>` is written after `<devicelayouts>` / `<simple-id>`.
- Nodes without x/y/w/h, including the documented example, give zones without the required position attributes.
- The documented filter example `{'type': 'filter', 'name': 'Region'}` creates a filter zone without a field,
  and lacks the worksheet.
- The filter reference has no datasource name.
- An unknown worksheet or node type reports success.
- Worksheet zones get `type-v2="layout-basic"`, so `tableau_list_dashboards` counts 0 worksheet zones.

## WHERE

- `src/tableau_local_mcp/tools/dashboard_layout.py` (`BuildLayoutTreeInput`, `tableau_build_layout_tree`)
- `tests/tools/test_dashboard_layout.py`

## WHAT

```python
def _build_zone(
    node: Any, parent: etree._Element, zones: etree._Element, root: etree._Element,
    dashboard_name: str, box: tuple[int, int, int, int],
) -> None:
    """Add the zone for node and its children inside box (x, y, w, h); given x/y/w/h win.

    Raises:
        ValueError: For a node that isn't a dict, an unknown type, an unknown worksheet,
            or a filter without worksheet/field or without a matching worksheet filter.
    """
```

Module-level function, replacing the nested one.

## HOW

- Remove the old `dashboard/zones`, then `zones = _insert_in_order(dash, "zones", _DASHBOARD_ORDER)`.
- `_build_zone(params.layout_tree, zones, zones, root, name, (0, 0, 100000, 100000))`.
- Zones via `_add_zone`. Worksheets: `{"name": n}` + `_add_viewpoint`. Filters: `{"name": ws, "type-v2":
  "filter", "param": _quick_filter_param(...)}`. Text: `type-v2="text"` + `_add_formatted_text`.
  Blank: `type-v2="empty"`.
- Catch `ValueError` → `f"Error: {e}"`. The tree is stored only on success, so nothing changes on an error.
- New `layout_tree` description: "Root container as a dict. Node types: 'vert' / 'horz' (with 'children'),
  'worksheet' ('name'), 'filter' ('worksheet' and 'field'; the worksheet must filter on the field),
  'text' ('text'), 'blank'. Optional x/y/w/h (0–100000): without them the root fills the dashboard and
  children split their parent evenly. Example: {'type': 'vert', 'children': [{'type': 'worksheet', 'name':
  'Sales'}, {'type': 'filter', 'worksheet': 'Sales', 'field': 'Region'}]}".
- If `dashboard_layout.py` is above 600 lines after this step: move `BuildLayoutTreeInput`,
  `_build_zone` and `tableau_build_layout_tree` into a new `src/tableau_local_mcp/tools/dashboard_tree.py`.
  Then add it to the imports in `server.py`, point `tests/test_failed_calls.py` and
  `tests/test_name_lookups.py` at it, and move the tree tests below from
  `tests/tools/test_dashboard_layout.py` into a new `tests/tools/test_dashboard_tree.py` together with the code.

## ALGORITHM

```
if not isinstance(node, dict): raise ValueError("Each layout node must be a dict, got …")
x, y, w, h = (node.get(k, d) for k, d in zip("xywh", box)); kind = node.get("type", "vert")
if kind in ("vert", "horz"):
    z = _add_zone(parent, zones, x, y, w, h, {"type-v2": "layout-flow", "param": kind}); kids = node.get("children", []); n = len(kids)
    for i, kid in enumerate(kids): box_i = (x, y + i*h//n, w, h//n) if vert else (x + i*w//n, y, w//n, h); _build_zone(kid, z, …, box_i)
elif kind == "worksheet": check name exists → zone {"name": name}; _add_viewpoint
elif kind == "filter": require worksheet and field; ws must exist; param = _quick_filter_param → zone
elif kind == "text": zone {"type-v2": "text"}; _add_formatted_text(zone, node.get("text", ""))
elif kind == "blank": zone {"type-v2": "empty"}
else: raise ValueError(f"Unknown node type '{kind}'. Use: vert, horz, worksheet, filter, text, blank")
```

## DATA

Reply unchanged on success (`Successfully built layout tree for dashboard '…'.` — `tests/test_name_lookups.py`
relies on it).

## TESTS

`tests/tools/test_dashboard_layout.py` (uses `dashboard_workbook`; in `tests/tools/test_dashboard_tree.py` only if
`tools/dashboard_tree.py` is extracted, see HOW):

- the documented example (with a worksheet filter on Region added first) → `schema_errors == []`;
  `<zones>` before `<devicelayouts>`; every zone has x/y/w/h;
- positions: root `0/0/100000/100000`; two children of `vert` get `h=50000`, `y=0` and `y=50000`; a
  child's own `h` wins;
- the worksheet zone has `name="Sheet 1"` and no `type-v2`; `tableau_list_dashboards` reports 1 worksheet zone;
- the filter zone's `param` equals the worksheet filter's `column` (with datasource);
- errors, each leaving the workbook unchanged: filter without `field`, filter without `worksheet`,
  unknown worksheet, unknown node type, filter on a field the worksheet doesn't filter;
- a worksheet node for a second worksheet adds its viewpoint;
- a layout tree that places Sheet 1 again on "D" (from `dashboard_workbook`, whose window already has the
  Sheet 1 viewpoint) → exactly one `viewpoint[@name='Sheet 1']` in the window afterwards (once-only
  behaviour of `_add_viewpoint`, step 12);
- zone ids are unique.

Existing tests that exercise this step: `tests/test_failed_calls.py` (`layout_tree`),
`tests/test_name_lookups.py` (`layout`, `layout-unknown`).
Slow / integration tests: `tests/test_tool_snapshot.py` must still pass unchanged.
