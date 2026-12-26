# Step 1: Device-layout zones get their own place text

## LLM prompt

Read `pr_info/steps/summary.md` and this file, then implement step 1 only. TDD: write the
tests first, then the change. One commit for the step.

## WHERE

- `src/tableau_local_mcp/field_uses.py`: `_Scanner._place`
- `tests/test_field_uses_places_workbook.py`
- `docs/architecture/architecture.md` (the `field_uses.py` bullet: one clause)

## WHAT

No new function. In `_Scanner._place`, the `zone` branch adds the layout to the place when the
zone sits inside a `<devicelayout>`.

## ALGORITHM

```
if tag == "zone":
    zone = _ZONES.get(elem.get("type-v2", ""))
    if zone is None: return None
    layout = next(elem.iterancestors("devicelayout"), None)
    if layout is not None:
        zone = f"{zone} in the {layout.get('name', 'device').lower()} layout"
    return zone, "use"
```

## DATA

The place of such a zone becomes e.g. `parameter control in the phone layout` or
`filter card in the tablet layout`. Zones of the dashboard's own `<zones>` keep `filter card`,
`parameter control` and `text`.

## TESTS

- `tests/test_field_uses_places_workbook.py`: two new `_Place` cases on the existing dashboard
  helpers. One puts a `paramctrl` zone in a `<devicelayouts><devicelayout name='Phone'>` of
  the dashboard and expects `("use", "dashboard", "Dash", "parameter control in the phone
  layout")`. The other does the same for a filter card. The existing zone cases stay
  unchanged. The schema check in `_check_place` must accept the workbook. If Tableau's schema
  doesn't accept a zone in a `<devicelayout>` as written, write one line to
  `pr_info/.blocked.txt` and stop.
- Slow or integration tests: none.
