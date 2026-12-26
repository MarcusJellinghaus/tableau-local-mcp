# Step 7: parameter descriptions give the ranges

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_7.md`: give every
> dashboard size and position parameter a short description with its range, and raise
> `TOOL_LIST_LIMIT` in `tests/test_mcp_client.py` only if the tool list no longer fits.
> One commit.

## WHERE

- `src/tableau_local_mcp/tools/dashboards.py`: `DashboardZoneInput`, `CreateDashboardInput`,
  `ModifyDashboardInput`
- `src/tableau_local_mcp/tools/dashboard_layout.py`: `AddDashboardObjectInput`,
  `AddDashboardFilterInput`, `AddDashboardContainerInput`, `SetDashboardLayoutInput`,
  `SetDashboardDeviceInput`
- `src/tableau_local_mcp/tools/dashboard_tree.py`: `BuildLayoutTreeInput.layout_tree`
- `tests/test_mcp_client.py`: `TOOL_LIST_LIMIT`, only if needed

## WHAT

Only `description=` texts change; types and defaults stay. Keep them short, as they count
towards `TOOL_LIST_LIMIT`:

| Fields | Description |
|---|---|
| zone `x` (all zone tools, sheet of create) | `"X position, 0-100000"` |
| zone `y` | `"Y position, 0-100000"` |
| zone `w` | `"Width, 1-100000"` |
| zone `h` | `"Height, 1-100000"` |
| `add_ws_x` / `add_ws_y` | `"X of added worksheet, 0-100000"` / `"Y of added worksheet, 0-100000"` |
| `add_ws_w` / `add_ws_h` | `"Width of added worksheet, 1-100000"` / `"Height of added worksheet, 1-100000"` |
| `tableau_set_dashboard_layout` `x`/`y`/`w`/`h` | `"New X, 0-100000"`, `"New Y, 0-100000"`, `"New width, 1-100000"`, `"New height, 1-100000"` |
| create `width` / `height` | `"Width in pixels, 1-2147483647"` / `"Height in pixels, 1-2147483647"` |
| modify `new_width` / `new_height` | `"New fixed width in pixels, 1-2147483647"` / `"New fixed height in pixels, 1-2147483647"` |
| set size `width` / `height` | `"Width in pixels, 1-2147483647 (fixed)"` / `"Height in pixels, 1-2147483647 (fixed)"` |
| set size `min_width` ... `max_height` | `"Min width, 1-2147483647 (range)"` and the same pattern |
| layout tree | replace `"Optional x/y/w/h (0–100000)"` with `"Optional x/y (0–100000) and w/h (1–100000)"` |

Existing texts that carry other information (e.g. `(for range)`) keep it in the short
form shown.

## HOW

- `tests/tool_snapshot.json` strips descriptions, so it doesn't change.
- After the change, run `check_file_size`. If `dashboards.py` exceeds 600 lines, write one
  line to `pr_info/.blocked.txt` and stop.
- Run `tests/test_mcp_client.py::test_tool_list_size_budget`. If it fails, measure the size
  with a scratch probe that calls `_tool_list_size` as the test does, and set
  `TOOL_LIST_LIMIT` to the measured size plus 5%, rounded up to a hundred, as its comment
  describes.

## ALGORITHM

None.

## DATA

None.

## TESTS

- No new tests; the descriptions have no behaviour.
- `tests/test_mcp_client.py` (`test_tool_list_size_budget`) and `tests/test_tool_snapshot.py`
  must pass.

Slow or integration tests: `tests/test_mcp_client.py`.
