# Step 9: removing the child that fills the rest repairs its container

## LLM prompt

Read `pr_info/steps/summary.md` and issue #177 ("Decisions" 8, "Scope", "Constraints"), then
implement this step (`pr_info/steps/step_9.md`) only. Write the tests first, then the code.
One commit.

## WHERE

- `src/tableau_local_mcp/dashboard_sizing.py`: `_is_free`, `_repair_container`, `_remove_zones`
- `src/tableau_local_mcp/dashboard_xml.py`: `_remove_filter_zones` removes through
  `_remove_zones` (covers `tableau_remove_worksheet_filter`, `tableau_add_worksheet_filter`,
  `tableau_add_relative_date_filter` without changes there)
- `src/tableau_local_mcp/tools/dashboards.py`: `remove_zone_id` of `tableau_modify_dashboard`
- `src/tableau_local_mcp/tools/worksheets_manage.py`: `tableau_remove_worksheet`
- `docs/architecture/architecture.md`: `_remove_filter_zones` repairs containers
- Tests: new cases in `tests/test_dashboard_sizing_xml.py` and
  `tests/tools/test_dashboard_container_sizes.py`; `tests/test_dashboard_xml.py`

## WHAT

```python
def _is_free(zone: etree._Element) -> bool
def _repair_container(container: etree._Element) -> None
def _remove_zones(zones: Iterable[etree._Element]) -> None
```

## HOW

- `_is_free`: `_in_flow(zone)`, container not even, zone visible, not fixed (`is-fixed`
  true/1), not content (`_is_content` with its `_zone_kind`).
- `_remove_zones` decides `_is_free` for each zone before removing it, removes all zones, then
  repairs each container that lost a free child once.
- `_repair_container` acts only when the container itself is a `horz`/`vert` flow container
  (`_zone_kind(container)` in `horz`/`vert`) with no `<zones>` ancestor whose `is-pixels` is
  true/1, is not even and has no free child left. This is not `_in_flow(container)`, which
  tests the container's parent. It clears `is-fixed`/`fixed-size` on the last visible child that contains a sheet and
  gives its sheets the fit of the container's direction (`_apply_fits`, the dashboard's name and
  root from the container's ancestors), also when the child has no siblings left. No such child
  → nothing changes. Device layouts go the same way.
- Removal adds no reply notes.
- `tableau_remove_worksheet` collects every zone of the sheet first, then calls `_remove_zones`
  once; viewpoints are removed after that, as today.

## ALGORITHM (`_remove_zones`)

```
lost_free = {}
for z in zones: parent = z.getparent(); lost_free[parent] = lost_free.get(parent, False) or _is_free(z)
for z in zones: z.getparent().remove(z)
for container, lost in lost_free.items(): if lost: _repair_container(container)
```

## DATA

None returned; `_remove_filter_zones` keeps returning its labels.

## TESTS

- `[chart '200px', chart]` in `horz`, remove the free chart (`remove_zone_id`) → the first chart
  loses `is-fixed` and gets `fit-width`
- all children fixed on purpose, one removed → container unchanged; even container → unchanged
- removing a fixed child → nothing repaired
- `tableau_remove_worksheet` removing two zones of one container → repaired once; a zone in a
  device layout repaired too
- `_remove_filter_zones` removing the free filter card of a row → repair runs
- container without a sheet left → unchanged
- schema-valid results

Slow or integration tests: `tests/schema_cases/` (remove worksheet, modify dashboard and filter
cases).
