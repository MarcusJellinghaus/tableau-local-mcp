# Step 1: schema-order helper, `<dashboards>` placement, empty `<dashboards>` removed

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_1.md`). Implement step 1 only:
> write the tests first and see them fail, then the code, then run the project's checks. One commit.

## Bugs fixed

- `tableau_create_dashboard`: in a workbook without `<dashboards>`, the element is appended after `<windows>`.
- `tableau_remove_dashboard`: removing the last dashboard leaves an empty `<dashboards>`.

## WHERE

- `src/tableau_local_mcp/xml_helpers.py`
- `src/tableau_local_mcp/tools/dashboards.py`
- `tests/tools/test_dashboards.py`

## WHAT

```python
# xml_helpers.py
_WORKBOOK_ORDER: list[str]   # child tags of <workbook>, from WorkbookFile-CT in twb_2026.3.0.xsd
_DASHBOARD_ORDER: list[str]  # ["layout-options", "repository-location", "style", "size",
                             #  "datasources", "datasource-dependencies", "zones",
                             #  "devicelayouts", "simple-id"]  (check against DashboardDoc-G)

def _insert_in_order(parent: etree._Element, tag: str, order: list[str]) -> etree._Element: ...
def _insert_in_ds_order(ds: etree._Element, tag: str) -> etree._Element:  # now a wrapper
    return _insert_in_order(ds, tag, _DS_ELEMENT_ORDER)
```

## HOW

- `tableau_create_dashboard`: if `root.find("dashboards")` is None →
  `_insert_in_order(root, "dashboards", _WORKBOOK_ORDER)`.
- `tableau_remove_dashboard`: after removing the dashboard, if `len(dashboards) == 0` →
  `root.remove(dashboards)`.
- Update the docstring of `_insert_in_ds_order` / the `_insert_in_order` docstring to say which order lists exist.

## ALGORITHM (`_insert_in_order`, the existing logic of `_insert_in_ds_order`)

```
if tag not in order: return SubElement(parent, tag)
pos = 0
for i, child in enumerate(parent):
    if child.tag in order and order.index(child.tag) <= order.index(tag): pos = i + 1
elem = Element(tag); parent.insert(pos, elem); return elem
```

## DATA

`_insert_in_order` returns the new element, already inserted.

## TESTS

- `tests/tools/test_dashboards.py`:
  - create a dashboard on `sheet_workbook([...])` → `schema_errors(path) == []` and `<dashboards>`
    comes directly before `<windows>`;
  - create then remove the only dashboard → `root.find("dashboards") is None` and `schema_errors == []`;
  - removing one of two dashboards keeps `<dashboards>`.
- Existing tests that exercise this step: `tests/test_failed_calls.py`, `tests/test_round_trips.py`,
  `tests/test_name_lookups.py`, `tests/tools/test_actions.py` (all use `tableau_create_dashboard`).
- Slow / integration tests: none.
