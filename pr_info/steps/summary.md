# Summary: dashboard tools check sizes and positions (#111)

## Goal

Dashboard tools write sizes and positions as given today; negative, zero and huge values
report success. After this change:

- Dashboard width and height, also as range bounds, are 1 to 2147483647.
- Zone `x` and `y` are 0 to 100000, `w` and `h` 1 to 100000.
- Any other value is an error that names the parameter, its value and the range, e.g.
  `Error: add_ws_w is -5; it must be 1 to 100000.` The workbook stays unchanged.
- A zone whose `x + w` or `y + h` is above 100000 is written; the reply says it reaches
  over the edge.
- Every size and position parameter's description gives its range.

## Design

Three small helpers in `dashboard_xml.py`, called by each tool where it uses a value
(`_check_zone` and `_edge_notes` come with step 1, `_check_dashboard_size` with step 3):

| Helper | What it does |
|---|---|
| `_check_dashboard_size(name, value) -> None` | Raises `ValueError("<name> is <value>; it must be 1 to 2147483647.")` outside the range. |
| `_check_zone(x, y, w, h, prefix="") -> None` | Checks each value that isn't `None`: `x`, `y` 0–100000, `w`, `h` 1–100000. The message names the value `prefix + letter`, so the caller gets its own parameter name: `""` → `w`, `"add_ws_"` → `add_ws_w`, `"worksheets[1]."` → `worksheets[1].w`. |
| `_edge_notes(zones) -> str` | Reads `x`/`y`/`w`/`h` from written `<zone>` elements; one line per zone over the edge, e.g. `Zone 7 reaches over the right edge (x + w = 150000 > 100000).`, followed by a blank line; `""` when none. |

Design decisions (from the issue, kept simple):

- **Check where the value is used, before `_store_workbook`.** Tools edit a deep copy from
  `_parse_workbook_for_edit` and store it only on success, so raising a `ValueError` at any
  point before `_store_workbook` leaves the workbook unchanged. No rollback code.
- **Callers check, the writers stay as they are.** `_set_fixed_size` and `_add_zone` are
  unchanged: only the caller knows the parameter's name, and three tools write zones or
  range bounds without these helpers anyway.
- **No limits in the input models.** The fields stay plain `int`, so the input schemas and
  `tests/tool_snapshot.json` don't change. Limits in the models couldn't cover the layout
  tree.
- **Values a call ignores are not checked** (e.g. `width` with `size_type='automatic'`,
  sheet `x`/`y`/`w`/`h` outside `layout='custom'`, `add_ws_*` without `add_worksheet`).
  **Values already in the file are not checked** (a kept width, the other values of a zone
  that `tableau_set_dashboard_layout` moves).
- **The edge note reads the zone after it is written.** It works the same for every tool,
  and `tableau_set_dashboard_layout` with only `x` gets the note from the zone's `w` in the
  file without extra code. A missing or non-numeric value in the file gives no note.
  Every reply places the note just before its `**Important:**` line.
- **Layout tree:** `_build_zone` gets the node's path (`layout_tree`,
  `layout_tree.children[1]`, ...). Given values are checked with prefix `"<path>."`;
  values computed by splitting the parent are checked with prefix `"<path>: computed "`,
  e.g. `layout_tree.children[1]: computed h is 0; it must be 1 to 100000.` The check runs
  after `int()`, so 0.9 is refused as 0. Some calls that succeed today become errors.
- **`except ValueError`** is added to `tableau_create_dashboard`,
  `tableau_add_dashboard_container` and `tableau_set_dashboard_layout`, so their replies read
  `Error: <message>` instead of `Error: ValueError: <message>`.

## Files

Modified:

- `src/tableau_local_mcp/dashboard_xml.py`: the three helpers and two constants
- `src/tableau_local_mcp/tools/dashboard_layout.py`: object, filter, container, set layout,
  set size; field descriptions
- `src/tableau_local_mcp/tools/dashboards.py`: create and modify dashboard; field
  descriptions
- `src/tableau_local_mcp/tools/dashboard_tree.py`: path argument, checks, notes,
  description
- `tests/tools/test_dashboard_tree.py`: layout tree cases
- `tests/test_mcp_client.py`: `TOOL_LIST_LIMIT`, only if the new descriptions need it
- `docs/architecture/architecture.md`: the `dashboard_xml.py` line mentions the range checks

Created:

- `tests/tools/test_dashboard_bounds.py`: cases for every tool except the layout tree
  (`tests/tools/test_dashboard_layout.py` is at the size limit)

## Steps

1. Zone helpers, used by the zone tools: object, filter, container
2. `tableau_set_dashboard_layout`
3. Size helper, used by `tableau_set_dashboard_size`
4. `tableau_create_dashboard`
5. `tableau_modify_dashboard`
6. `tableau_build_layout_tree`
7. Parameter descriptions give the ranges
