# Step 3 — `zone_name` in `tableau_set_dashboard_layout` finds the sheet's zone first

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_3.md`)
only. Steps 1 and 2 are done; `tests/tools/test_dashboard_sheet_zones.py` exists with the
fixture `card_workbook` and helper `_zone`. Write the tests first, then the code. Produce
exactly one commit with tests, implementation and all checks passing.

## WHERE

- `src/tableau_local_mcp/tools/dashboard_layout.py`: zone lookup in
  `tableau_set_dashboard_layout`, and its docstring.
- `tests/tools/test_dashboard_sheet_zones.py`: add the layout tests.

## WHAT

Replace the `next(...)` lookup:

```python
matches = [z for z in dashboard_zones if z.get(key) == identifier]
if key == "name":
    # Stable: the first zone showing the sheet, else the first zone with the name
    matches.sort(key=lambda z: _zone_kind(z) != "worksheet")
target_zone = matches[0] if matches else None
```

Docstring of `tableau_set_dashboard_layout`: add "A name finds the zone showing that
worksheet first (not its filter cards or legends), else the first zone with the name."
Do not change `description=` or the `zone_name` field description
(`tests/tool_snapshot.json` stays unchanged).

## HOW

- Add `from tableau_local_mcp.xml_helpers import _zone_kind` (merge into an existing
  `xml_helpers` import if there is one).
- `zone_id` behaviour is unchanged: a repeated id still means the first match.
- The "not found" error and everything after the lookup stay as they are.

## ALGORITHM

```
matches = dashboard zones (own <zones> only) whose key attribute == identifier
if looking up by name: stable sort, kind "worksheet" first
target = matches[0] or None -> None gives the existing "not found" error
```

## DATA

Unchanged reply format; only which zone gets the new x/y/w/h.

## TESTS

Add to `tests/tools/test_dashboard_sheet_zones.py`:

```python
@pytest.mark.parametrize("sheet_zone", ["kept", "removed"])
def test_zone_name_moves_the_sheet_zone_first(card_workbook, run_tool, sheet_zone):
    # "kept":    move the card before the sheet zone in the cache
    #            (_zone(path, sheet_id).addprevious(_zone(path, card_id)));
    #            the sheet zone moves, the card keeps its x/y/w/h
    # "removed": add a second Region card (tableau_add_dashboard_filter again,
    #            id from its reply), remove the sheet zone from the cache; now
    #            "Sheet 1" is a name only filter cards have:
    #            the first card moves, the second keeps its x/y/w/h
    record x/y/w/h of the zones that must stay
    tableau_set_dashboard_layout(dashboard_name="D", zone_name="Sheet 1",
                                 x=1000, y=2000, w=30000, h=40000)
    assert reply starts with "✅"
    assert the zone that must move has x/y/w/h == "1000"/"2000"/"30000"/"40000"
    assert the other zones' x/y/w/h are unchanged
```

Slow or integration tests: none.
