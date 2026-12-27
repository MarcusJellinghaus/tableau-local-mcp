# Step 2: XML writers and dashboard fits in `dashboard_sizing.py`

## LLM prompt

Read `pr_info/steps/summary.md` and issue #177 ("Decisions" 3, "Constraints"), then implement
this step (`pr_info/steps/step_2.md`) only. Write the tests first, then the code. No tool's
behaviour changes; `_add_viewpoint` and the zoom part of `_set_zoom` only move. One commit.

## WHERE

- `src/tableau_local_mcp/dashboard_sizing.py`: new writers; `_add_viewpoint` moved in from
  `dashboard_xml.py`; `_write_zoom` taken out of `_set_zoom`
- `src/tableau_local_mcp/dashboard_xml.py`: `_add_viewpoint` removed
- `src/tableau_local_mcp/tools/dashboards.py`, `tools/dashboard_tree.py`: import
  `_add_viewpoint` from `dashboard_sizing`
- `src/tableau_local_mcp/tools/worksheets_manage.py`: `_set_zoom` calls `_write_zoom`
- New: `tests/test_dashboard_sizing_xml.py`
- `docs/architecture/architecture.md`: the `dashboard_sizing.py` bullet names the writers

## WHAT

```python
def _write_sizes(container: etree._Element, plan: Plan, children: list[etree._Element]) -> None
def _move_zone(zone: etree._Element, box: tuple[int, int, int, int]) -> None
def _sheets_in(zone: etree._Element) -> list[str]
def _add_viewpoint(root: etree._Element, dashboard_name: str, sheet: str) -> etree._Element | None
def _write_zoom(vp: etree._Element, zoom_type: str | None) -> bool
def _apply_fits(root: etree._Element, dashboard_name: str, needs: dict[str, set[str]]) -> str
```

## HOW

- `_write_sizes`: `plan.even` → `layout-strategy-id='distribute-evenly'` on the container and
  `is-fixed`/`fixed-size` removed from every child. Otherwise `layout-strategy-id` removed;
  a child with `plan.fixed[i]` gets `is-fixed='true' fixed-size='<px>'`, every other one loses
  both. Hidden children are left as they are. Attributes are cleared as well as set.
- `_move_zone`: sets the zone's `x/y/w/h` to `box` and scales the digit `x/y/w/h` of every
  descendant linearly from the old box to the new one.
- `_sheets_in`: names of the zones in `zone.iter("zone")` with `_zone_kind(z) == "worksheet"`,
  each once, in document order (filter cards and legends carry the sheet's name too).
- `_add_viewpoint`: unchanged behaviour, now returns the viewpoint (existing or new), or None when
  the dashboard has no window.
- `_write_zoom`: the `<zoom>` part of today's `_set_zoom`: `None` removes `<zoom>`; else `<zoom>`
  after an optional `<current-page>`, else first; returns whether `vp` changed. `_set_zoom` keeps
  finding/creating the worksheet window's `<viewpoint>` and removing it when left empty.
- `_apply_fits`: `needs` maps a sheet to `{"width"}`, `{"height"}` or both.

## ALGORITHM (`_apply_fits`)

```
covers = {None: {}, "fit-width": {"width"}, "fit-height": {"height"}, "entire-view": {"width", "height"}}
for sheet, dims in needs: vp = _add_viewpoint(root, dashboard_name, sheet)
    if vp is None: collect sheet for "no window" note; continue
    have = covers[current zoom type]; if dims <= have: continue
    want = have | dims → "entire-view" if both else "fit-width"/"fit-height"; _write_zoom(vp, want)
return one sentence naming each sheet and its fit, plus the "no window" sentence; "" if nothing
```

## DATA

`_apply_fits` returns e.g. `"Fit on this dashboard: 'Sales' Fit Height, 'Map' Entire View."`.

## TESTS

`tests/test_dashboard_sizing_xml.py`, on small XML snippets:

- `_write_sizes`: even sets the strategy and clears an old `is-fixed='1'`; fixed plan sets
  `is-fixed='true' fixed-size='200'` and removes `layout-strategy-id`; hidden child untouched
- `_move_zone`: nested zones scaled with their container
- `_sheets_in`: a filter card of the same sheet is not counted twice and not counted as a sheet
- `_apply_fits`: new fit; existing `fit-width` + need height → `entire-view`; existing
  `entire-view` kept; dashboard without window → note
- existing tests of `tableau_set_worksheet_size` and of `_add_viewpoint` callers pass unchanged

Slow or integration tests: none.
