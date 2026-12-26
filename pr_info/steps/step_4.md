# Step 4: Measure Values in the search

## LLM prompt

Read `pr_info/steps/summary.md` and this file. Implement step 4 only: add
`_measure_values` and `_instance_label` to `src/tableau_local_mcp/field_uses.py` and let
the scan report the measures shown through Measure Values. Write the tests first, then
the code. Update the `field_uses.py` bullet in `docs/architecture/architecture.md`. One
commit.

## WHERE

- `src/tableau_local_mcp/field_uses.py`
- `tests/test_field_uses.py`
- `docs/architecture/architecture.md`

## WHAT

```python
def _measure_values(root: etree._Element, ws: etree._Element) -> list[tuple[str, str]]: ...
def _instance_label(root: etree._Element, ds_name: str, instance: str) -> str: ...
```

## HOW

`_scan` calls `_measure_values` for each direct child of `<worksheets>` and records one
`_Ref` per measure: resolved with `_resolve_chain`, kind sheet, place
`Measure Values (<aggregation>)`, the derivation in lower case, `None` as `as is`.
On a sheet where `_measure_values` returns measures, the generic attribute read
(`_CHAIN_RE`, step 2) skips the member groupfilters of its Measure Names filter, so a
member is not also reported as `filter`; it appears once, as Measure Values. On a
sheet without `[Multiple Values]` the generic read stays and reports it as `filter`.

## ALGORITHM

```
_measure_values(root, ws):
    if no chain in rows, cols or pane encodings ends with "[Multiple Values]": return []
    members = member groupfilters of the view filters on "[:Measure Names]" (quotes stripped)
    if members: return [(ds, instance) of each member]
    candidates = quantitative column-instances in the sheet's datasource-dependencies
    used = chains in rows, cols, pane encodings, view filters and sorts
    return the candidates not in used, as (ds name, instance name)
```

`_instance_label`: look the instance up in `_instance_columns`; the column's field with
`datatype='table'` → `row count`; derivation `None` → caption; else
`DERIVATION(caption)`, e.g. `SUM(Amount)`.

## DATA

`_measure_values` returns `[(ds name, bracketed instance name), ...]` in file order.

## TESTS

`tests/test_field_uses.py`:

- With a Measure Names filter listing `sum:Amount:qk`: only that measure; Amount's
  uses on that sheet are exactly one `Measure Values (sum)` use and no `filter` use.
- Without a filter: the quantitative instances no shelf, encoding, filter or sort uses.
- The sample (a 26.3 copy of `demo.twbx` built in the test from
  `llm_test_setups.SAMPLE` and `_edit`, as the `sample` fixture of
  `tests/tools/conftest.py` does; that fixture isn't reachable from `tests/`): `_measure_values` of
  "Sheet 1" labels as `SUM(Amount)` and `row count`; `_find_uses` for Amount is not empty.
- A sheet without `[Multiple Values]` gives [].

Slow or integration tests: none.
