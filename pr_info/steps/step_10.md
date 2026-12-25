# Step 10 — `sorts.py`: write schema sort forms, remove all sort forms

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_10.md`). Implement step 10 only:
> write the tests in `tests/tools/test_sorts.py` (new) and `tests/test_schemas.py` first, see them fail,
> then change `src/tableau_local_mcp/tools/sorts.py`. All checks must pass; finish with one commit.

## WHERE

- `src/tableau_local_mcp/tools/sorts.py`
- `tests/tools/test_sorts.py` (new; uses the `write_twb` and `run_tool` fixtures),
  `tests/test_schemas.py` (uses `run_tool`)

## WHAT

`tableau_add_sort`, `tableau_remove_sort` (signatures unchanged). Module constant:

```python
_AGG_PREFIX = {"sum": "sum", "avg": "avg", "min": "min", "max": "max", "count": "cnt"}
```

## HOW

Imports: add `_insert_after_last`, `_ref_matches_field`, `_SORT_TAGS`, `_VIEW_PRECEDING`.

`tableau_add_sort` — build the element detached, then replace:
- `natural` → `<natural-sort column direction/>`.
- `field` → `<computed-sort column direction using="[ds].[{prefix}:{Name}:qk]"/>`; `prefix` from
  `_AGG_PREFIX[params.sort_aggregation.lower()]`, unknown aggregation → error; no
  `user:sort-by-field-aggregation`.
- `manual` → `<manual-sort column direction><dictionary><bucket>"v"</bucket>…</dictionary></manual-sort>`
  (one `<dictionary>`, one `<bucket>` per value, value wrapped in double quotes).
- After all checks pass: remove direct `view` children with tag in `_SORT_TAGS` and
  `column == qualified`, then `_insert_after_last(view, sort_elem, _VIEW_PRECEDING)`.

`tableau_remove_sort`:
- Find `view = ws.find("table/view")`; none → "No matching sorts found.".
- `ds, _ = _find_ws_datasource(root, ws)`.
- Candidates: direct `view` children with tag in `_SORT_TAGS` (attribute `column`), and
  `view.findall("shelf-sorts/shelf-sort-v2")` (attribute `dimension-to-sort`).
- Remove a candidate when no `field_name` is given or `_ref_matches_field(ds, attr, params.field_name)`.
- Remove a `<shelf-sorts>` that is left empty.

## ALGORITHM

`tableau_remove_sort`:
```
cands = [(e, "column") for e in view if e.tag in _SORT_TAGS]
cands += [(e, "dimension-to-sort") for e in view.findall("shelf-sorts/shelf-sort-v2")]
for e, attr in cands:
    if not field or _ref_matches_field(ds, e.get(attr, ""), field): e.getparent().remove(e); removed += 1
for ss in view.findall("shelf-sorts"): if len(ss) == 0: view.remove(ss)
```

## DATA

XML forms as in the issue, e.g.
`<computed-sort column="[federated.a].[none:Region:nk]" direction="DESC" using="[federated.a].[sum:Sales:qk]"/>`.
Replies unchanged.

## TESTS

`tests/tools/test_sorts.py`:
- `tableau_add_sort` natural / field / manual → `natural-sort`, `computed-sort` with `using` incl. the
  aggregation prefix (`count` → `cnt`), `manual-sort` with `<dictionary><bucket>"b"</bucket>…`; no
  `<sort>` element.
- Adding a computed sort on a field that has a natural sort → one sort element left for that column.
- Position: new sort before `aggregation`.
- `tableau_remove_sort` with `field_name` removes a `manual-sort`, a `natural-sort` and a
  `shelf-sort-v2` matched by `dimension-to-sort`; `Sales` doesn't remove a sort on `Sales Target`.
- `tableau_remove_sort` without `field_name` keeps a `<sort>` nested in a `table-calc` inside
  `datasource-dependencies` (fails today).

`tests/test_schemas.py`:
- On `workbook_with_sheet`: `tableau_add_sort` for natural, field (`sort_by_field="Amount"`) and manual on
  `Region` → `schema_errors(path) == []`.

Slow / integration tests: none.
