# Step 12: viewpoints for newly placed worksheets

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_12.md`). Implement step 12 only:
> write the tests first and see them fail, then the code, then run the project's checks. One commit.

## Decision implemented

Sheets newly placed on a dashboard get a viewpoint, as `tableau_create_dashboard` does. This step covers
`modify_dashboard(add_worksheet=…)`; the layout tree (step 14) uses the same helper.

## WHERE

- `src/tableau_local_mcp/dashboard_xml.py`
- `src/tableau_local_mcp/tools/dashboards.py` (`tableau_create_dashboard`, `tableau_modify_dashboard`)
- `tests/tools/test_dashboards.py`

## WHAT

```python
def _add_viewpoint(root: etree._Element, dashboard_name: str, sheet: str) -> None:
    """Add <viewpoint name=sheet> to the dashboard's window, once; no window → nothing."""
```

## HOW

- `modify_dashboard`: after adding the worksheet zone → `_add_viewpoint(root, params.dashboard_name, params.add_worksheet)`.
- `create_dashboard`: build the window's empty `<viewpoints>` as today, then call `_add_viewpoint` for each
  worksheet instead of the inline loop.

## ALGORITHM

```
win = first of root.findall("./windows/window") with class == "dashboard" and name == dashboard_name
if win is None: return
vps = win.find("viewpoints"); if None: vps = Element("viewpoints"); win.insert(0, vps)
if no vp in vps.findall("viewpoint") has name == sheet: SubElement(vps, "viewpoint", name=sheet)
```

## DATA

`<window class="dashboard" name="D"><viewpoints><viewpoint name="Sheet 2"/>…`

## TESTS

`tests/tools/test_dashboards.py`:

- a second worksheet (created with `tableau_create_worksheet`) added via `modify_dashboard(add_worksheet=…)`
  → the window has a viewpoint for it, `schema_errors == []`.
- Once-only behaviour (no second viewpoint for a sheet that already has one) is not tested through
  `modify_dashboard(add_worksheet="Sheet 1")`, which would place Sheet 1 twice on the dashboard. It is
  tested in step 14: a layout tree that places Sheet 1 again on "D", whose window already has its viewpoint.
  The layout tree only calls `_add_viewpoint` from step 14 on, so before then the test would pass without testing anything.

Slow / integration tests: none.
