# Step 2: `dashboard_xml.py` — find dashboard, zones, size, add zone

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_2.md`). Implement step 2 only:
> write the tests first and see them fail, then the code, then run the project's checks. One commit.

## Bugs fixed

- Dashboards without `<size>` or `<zones>` get them after `<simple-id>` (in `modify_dashboard`,
  `add_dashboard_object`, `add_dashboard_filter`, `add_dashboard_container`, `set_dashboard_size`).
- Zones are searched with `.//zones` / `.//zone`, which can reach `devicelayouts`. They must come from `dashboard/zones` only
  (also the zone counts of `tableau_list_dashboards`).

## WHERE

- Create `src/tableau_local_mcp/dashboard_xml.py`
- `src/tableau_local_mcp/tools/dashboards.py`, `src/tableau_local_mcp/tools/dashboard_layout.py`
- `.importlinter`, `docs/architecture/architecture.md`
- Create `tests/tools/conftest.py`, `tests/tools/test_dashboard_layout.py`; extend `tests/tools/test_dashboards.py`

## WHAT

```python
# dashboard_xml.py — imports only lxml and xml_helpers
def _find_dashboard(root: etree._Element, name: str) -> etree._Element | None: ...
def _dashboard_zones(db: etree._Element) -> etree._Element: ...   # get or create dashboard/zones
def _dashboard_size(db: etree._Element) -> etree._Element: ...    # get or create dashboard/size
def _add_zone(
    parent: etree._Element, zones: etree._Element,
    x: int, y: int, w: int, h: int, attrs: dict[str, str],
) -> etree._Element: ...
```

## HOW

- Replace the copies of "find dashboard by name", "find or create zones", "next zone id", "set x/y/w/h"
  in `modify_dashboard` (add_worksheet), `add_dashboard_object`, `add_dashboard_filter`,
  `add_dashboard_container` with these helpers. Attribute values stay as they are in this step.
- `<size>` creation in `modify_dashboard` and `set_dashboard_size` → `_dashboard_size(db)`.
- `set_dashboard_layout` and `modify_dashboard` (remove zone) search `db.find("zones").iter("zone")`
  only (return "not found" when there is no `zones`).
- `tableau_list_dashboards` counts its worksheet and total zones from `db.find("zones").iter("zone")`
  (0 when there is no `zones`) instead of `db.findall(".//zone")`, so devicelayout zones are not counted.
- `.importlinter` layers: `workbook_io` → `workbook_io | dashboard_xml`.
- `architecture.md`:
  - list `dashboard_xml.py: dashboard lookups and zone, size, title and filter helpers` among the core modules;
  - the import chain gains `dashboard_xml` → `xml_helpers`;
  - the rule on element order becomes "Children of a datasource, workbook or dashboard follow Tableau's
    element order: insert through `_insert_in_order`".

## ALGORITHM

```
_dashboard_zones: z = db.find("zones"); return z if z is not None else _insert_in_order(db, "zones", _DASHBOARD_ORDER)
_add_zone:
    ids = [int(z.get("id")) for z in zones.iter("zone") if z.get("id", "").isdigit()]
    zone = SubElement(parent, "zone"); zone.set("id", str(max(ids, default=0) + 1))
    set x, y, w, h; set each attrs item
    return zone
```

## DATA

- `_find_dashboard` → element or `None` (searches `./dashboards/dashboard`).
- `_add_zone` → the new `<zone>`.

## TESTS

- `tests/tools/conftest.py`: fixture `dashboard_workbook(sheet_workbook)` → path of a 26.3 workbook with
  Sheet 1 on dashboard "D" (made by `tableau_create_dashboard`).
- `tests/tools/test_dashboard_layout.py` (new), parametrised over the zone-writing tools of `dashboard_layout.py`:
  - zone tools (`add_dashboard_object` blank, `add_dashboard_container`): after removing `<zones>` from "D"
    (`<zones>` is required, so the tool must recreate it) → `schema_errors == []`;
  - size tool (`set_dashboard_size` automatic): after removing `<size>` from "D" → `schema_errors == []` and
    `<size>` comes before `<datasources>`;
  - a new zone's id is unique across nested zones;
  - `set_dashboard_layout` with the `zone_id` of a zone that exists only in a `devicelayout` → `Error …` (zone
    not found), and the cached workbook is byte-identical to before.
- `tests/tools/test_dashboards.py` (for `modify_dashboard`, which lives in `dashboards.py`):
  - `modify_dashboard` add_worksheet after removing `<zones>` from "D" → `schema_errors == []`;
  - `modify_dashboard` new_width + new_height after removing `<size>` from "D" → `schema_errors == []` and
    `<size>` comes before `<datasources>`;
  - `modify_dashboard` with `remove_zone_id` of a zone that exists only in a `devicelayout` does not remove it;
  - `tableau_list_dashboards` after adding a worksheet zone (`name="Sheet 1"`, no `type-v2`) only to a
    `devicelayout` of "D" → the reply's worksheet and total zone counts equal those from before the zone
    was added.
- Existing tests that exercise this step: `tests/test_failed_calls.py`, `tests/test_name_lookups.py`.
- Slow / integration tests: none.
