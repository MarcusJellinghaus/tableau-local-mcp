# Step 1: Device-layout zones and story-point values get their own place text

## LLM prompt

Read `pr_info/steps/summary.md` and this file, then implement step 1 only. TDD: write the
tests first, then the change. One commit for the step.

## WHERE

- `src/tableau_local_mcp/field_uses.py`: `_Scanner._place` and `_Scanner._attr_place`
- `tests/test_field_uses_places_workbook.py`
- `docs/architecture/architecture.md` (the `field_uses.py` bullet: one clause)

## WHAT

No new function.

- In `_Scanner._place`, the `zone` branch adds the layout to the place when the zone sits
  inside a `<devicelayout>`.
- In `_Scanner._place`, a `<currentDeltas>` or `<capturedDeltas>` element sets the place
  `story point value` (role `use`). Its subtree keeps that place, because `_enter` sets a
  place only while none is set. Today these values come out as `story` / `other: column`
  (e.g. `<datasource name='Parameters'><column name='[Parameters].[Parameter 1]'
  value='10'/>` in a story point). With the new place, step 2 can leave them out of the
  refusal, as the issue's "Leave" decision requires.
- In `_Scanner._attr_place`, the `Top N` / `condition` override for a `groupfilter`
  expression doesn't apply when the place is `story point value`, so a filter saved in a
  story point keeps that place.

`field_uses` output, and with it `tableau_get_field_dependencies`, shows these uses with the
new place texts.

## ALGORITHM

```
# _place, first check
if tag in ("currentDeltas", "capturedDeltas"):
    return "story point value", "use"
...
if tag == "zone":
    zone = _ZONES.get(elem.get("type-v2", ""))
    if zone is None: return None
    layout = next(elem.iterancestors("devicelayout"), None)
    if layout is not None:
        zone = f"{zone} in the {layout.get('name', 'device').lower()} layout"
    return zone, "use"

# _attr_place
if place != "story point value" and attr == "expression" and ...:   # Top N / condition
```

## DATA

- The place of a device-layout zone becomes e.g. `parameter control in the phone layout` or
  `filter card in the tablet layout`. Zones of the dashboard's own `<zones>` keep
  `filter card`, `parameter control` and `text`.
- Every reference inside a story point's `<currentDeltas>` or `<capturedDeltas>` has the
  place `story point value`, kind `story`, role `use`.

## TESTS

- `tests/test_field_uses_places_workbook.py`: two new `_Place` cases on the existing dashboard
  helpers. One puts a `paramctrl` zone in a `<devicelayouts><devicelayout name='Phone'>` of
  the dashboard and expects `("use", "dashboard", "Dash", "parameter control in the phone
  layout")`. The other does the same for a filter card. The existing zone cases stay
  unchanged. The schema check in `_check_place` must accept the workbook. If Tableau's schema
  doesn't accept a zone in a `<devicelayout>` as written, write one line to
  `pr_info/.blocked.txt` and stop.
- Same file: a story point whose `<currentDeltas>` holds the parameter value of `_STORY` in
  `tests/tools/test_parameters.py` (`<datasource name='Parameters'><column
  name='[Parameters].[Parameter 1]' value='10'/>`) and a filter with a condition on a field:
  both uses are `("use", "story", "Story", "story point value")`, none is `other: column`
  or `condition`.
- Slow or integration tests: none.
