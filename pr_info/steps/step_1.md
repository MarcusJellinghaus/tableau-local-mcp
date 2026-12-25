# Step 1 — Shared helpers in `xml_helpers.py`

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_1.md`). Implement step 1 only:
> write the tests in `tests/test_xml_helpers.py` first, see them fail, then change
> `src/tableau_local_mcp/xml_helpers.py` and `docs/architecture/architecture.md` as described. Do not
> touch tool modules. All checks must pass; finish with one commit.

## WHERE

- `src/tableau_local_mcp/xml_helpers.py`
- `docs/architecture/architecture.md`
- `tests/test_xml_helpers.py` (new)

## WHAT

```python
_SORT_TAGS: tuple[str, ...] = (
    "computed-sort", "manual-sort", "natural-sort", "alphabetic-sort", "sort",
)
_VIEW_PRECEDING: tuple[str, ...] = (
    "datasources", "mapsources", "datasource-dependencies", "filter", *_SORT_TAGS,
)

def _find_datasource(tree, datasource_name) -> tuple[etree._Element, str]   # changed
def _find_ws_datasource(root, ws, datasource_name=None) -> tuple[etree._Element, str]   # changed
def _resolve_field_full(simple_name, ds_elem, ds_name) -> dict[str, Any] | None   # changed
def _find_column_in_ds(ds, field_name, *, ignore_case: bool = False) -> etree._Element | None   # changed
def _ref_matches_field(ds: etree._Element, column_ref: str, field_name: str) -> bool   # new
def _insert_after_last(
    parent: etree._Element, elem: etree._Element, preceding: tuple[str, ...]
) -> etree._Element   # new
```

## HOW

- `_find_datasource`: replace `root.findall(".//datasource")` with `root.findall("./datasources/datasource")`.
  Nothing else changes (Parameters filter, messages).
- `_find_ws_datasource`: `top` becomes a list of `./datasources/datasource` without `Parameters`
  (workbook order). The `datasource_name` branch stays as is (adapted to the list).
- `_resolve_field_full`: both passes iterate `ds_elem.findall("column") + ds_elem.findall(".//column")`
  (duplicates are harmless: the first match returns).
- `_find_column_in_ds`: merge its two loops into one over the same direct-then-nested list; compare
  lower-cased values when `ignore_case`.
- `architecture.md`: the `xml_helpers.py` bullet becomes "shared XML lookups, the field matcher
  `_ref_matches_field`, `_insert_in_ds_order` and `_insert_after_last`"; add the rule "Filters and sorts
  in a worksheet's `<view>` go in through `_insert_after_last(view, elem, _VIEW_PRECEDING)`."

## ALGORITHM

`_find_ws_datasource` (auto-detect part):
```
deps = {d.get("datasource") for d in ws.findall(".//datasource-dependencies")}
shelves = text of table/rows + table/cols (empty when missing)
used = [ds for ds in top if ds.get("name") in deps or f"[{ds.get('name')}]" in shelves]
best = max(used or top, key=lambda ds: len(ds.findall("column")))   # max keeps the first on a tie
return best, best.get("name", "")
```

`_ref_matches_field`:
```
last = column_ref.rsplit("].[", 1)[-1].strip("[]").lower()
wanted = field_name.strip("[] ")
if wanted.count(":") >= 2: return last == wanted.lower()          # full form matches only itself
col = _find_column_in_ds(ds, wanted, ignore_case=True)
name = (col.get("name", "").strip("[]") if col is not None else wanted).lower()
parts = last.split(":")
return last == name or (len(parts) >= 3 and ":".join(parts[1:-1]) == name)
```

`_insert_after_last`:
```
pos = 0
for i, child in enumerate(parent):
    if child.tag in preceding: pos = i + 1
parent.insert(pos, elem)
return elem
```

## DATA

- `_ref_matches_field` → `bool`.
- `_insert_after_last` → the inserted `elem`.
- Other return types unchanged.

## TESTS

`tests/test_xml_helpers.py` (new; inline XML via `etree.fromstring` / `etree.ElementTree`):

- `_find_datasource(tree, None)` and `_find_datasource(tree, "Alpha")` on a workbook with one datasource
  `Alpha` and a worksheet whose `<view><datasources>` references it → returns the top-level datasource
  (fails today: "Multiple datasources … Alpha, Alpha").
- `_find_ws_datasource` tie: two datasources with equal column counts, both in the worksheet's
  `datasource-dependencies` → returns the first in workbook order; with the order swapped in the XML
  → returns the other one.
- `_find_ws_datasource` substring: datasources `federated.a` (more columns) and `federated.ab`;
  worksheet rows `[federated.ab].[none:X:nk]` only → returns `federated.ab`.
- `_resolve_field_full("Sales", …)` on a datasource whose `<connection>` holds a raw
  `<column name='Sales'/>` before the real `<column name='[Sales]' role='measure' type='quantitative'/>`
  → `prefix == "sum"` (today `none`).
- `_find_column_in_ds(ds, "region", ignore_case=True)` finds `Region`; without the keyword → `None`.
- `_ref_matches_field`:
  - `Sales` vs `[federated.a].[sum:Sales Target:qk]` → False; vs `[federated.a].[sum:Sales:qk]` → True;
  - `federated` (a datasource name) vs `[federated.a].[none:Region:nk]` → False;
  - caption `Profit Ratio` of `[Calculation_1]` vs `[federated.a].[usr:Calculation_1:qk]` → True;
  - `Order Date` matches `yr:Order Date:ok` and `none:Order Date:qk`;
  - `yr:Order Date:ok` matches only `[…].[yr:Order Date:ok]`, not `mn:Order Date:ok`;
  - unknown input `Foo` matches `[ds].[none:Foo:nk]`;
  - datasource filter form `[Region]` matches `Region`.
- `_insert_after_last(view, filter, _VIEW_PRECEDING)` on a view
  `datasources, datasource-dependencies, filter, aggregation` → new element at index 3, before
  `aggregation`.

Slow / integration tests: none.
