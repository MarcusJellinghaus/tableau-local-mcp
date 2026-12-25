# Step 13: quick filter

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_13.md`). Implement step 13 only:
> write the tests first and see them fail, then the code, then run the project's checks. One commit.

## Bug fixed

`tableau_add_dashboard_filter` writes measures as `none:…:nk`. `param` is also wrong for ordinal
dimensions (`ok`) and calculated measures (`usr:…:qk`).

## WHERE

- `src/tableau_local_mcp/dashboard_xml.py`
- `src/tableau_local_mcp/tools/dashboard_layout.py` (`tableau_add_dashboard_filter`)
- `tests/tools/test_dashboard_layout.py`

## WHAT

```python
def _quick_filter_param(root: etree._Element, ws: etree._Element, field_name: str) -> str:
    """Return the column of the worksheet's filter on field_name (internal name or caption).

    Raises:
        ValueError: If the worksheet doesn't filter on the field.
    """
```

## HOW

- `add_dashboard_filter`: `param = _quick_filter_param(root, ws, params.field_name)` replaces the
  `_find_ws_datasource` / `_find_column_in_ds` / `none:…:nk` code. Drop the now unused imports.
- Zone via `_add_zone(zones, zones, x, y, w, h, {"name": ws_name, "type-v2": "filter", "param": param})`.
- Catch `ValueError` → `f"Error: {e}"`.
- It does not use `_find_ws_datasource`, so #48's rewrite doesn't conflict.

## ALGORITHM

```
for filt in ws.findall("table/view/filter"):
    column = filt.get("column", ""); m = re.fullmatch(r"\[(.+)\]\.\[[^:\]]+:(.+):[^:\]]+\]", column)
    if not m: continue
    ds_name, internal = m.groups()
    if internal == field_name or caption of column [internal] in datasource ds_name == field_name: return column
raise ValueError(f"Worksheet '{ws name}' has no filter on '{field_name}'. Add one with tableau_add_worksheet_filter first.")
```

(Find the datasource by iterating `root.findall("./datasources/datasource")` and comparing `name`, not by an
XPath with the name in it.)

## DATA

`param="[federated.sales].[none:Region:nk]"`, or for a measure `"[federated.sales].[sum:Amount:qk]"`.

## TESTS

`tests/tools/test_dashboard_layout.py`:

- worksheet filter on Region (via `tableau_add_worksheet_filter`) → dashboard filter zone `name="Sheet 1"`,
  `type-v2="filter"`, `param` equal to the worksheet filter's `column`; `schema_errors == []`;
- quantitative worksheet filter on Amount → `param` ends with `[sum:Amount:qk]`;
- parametrised with the two cases above: the test adds the column to the datasource, sets a worksheet filter
  on it (`tableau_add_worksheet_filter`) and asserts that `param` equals the filter's `column`; each fails
  before the fix (the old code writes `none:…:nk`):
  - an ordinal dimension (`type='ordinal'`) → `param` ends with `:ok]`;
  - a calculated measure (`role='measure'` with a `<calculation>`) → `param` contains `[usr:` and ends with `:qk]`;
- no worksheet filter on the field → `Error …` naming `tableau_add_worksheet_filter`, workbook unchanged.

Slow / integration tests: none.
