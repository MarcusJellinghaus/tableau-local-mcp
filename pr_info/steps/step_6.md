# Step 6 — Reorder shelves and set axis: every datasource of the workbook

## LLM prompt

> Read `pr_info/steps/summary.md`, issue #106 (the rows for `tableau_reorder_shelves` and
> `tableau_set_axis`, the table-calc and `[Parameters]` rules) and this file. Implement
> step 6 only: tests first, then the changes in `tools/worksheets_modify.py` and
> `tools/formatting.py`. One commit.

## WHERE

- `src/tableau_local_mcp/tools/worksheets_modify.py`: `_shelf_ref` rewritten, `_QUALIFIED_REF` and `re` removed
- `src/tableau_local_mcp/tools/formatting.py`: `tableau_set_axis`
- `src/tableau_local_mcp/field_refs.py`: `_TABLE_CALC_PREFIXES`, and `_check_prefix` gets
  the set to check against
- `tests/tools/test_field_refs_shelves.py` (new); `tests/test_field_refs.py` (the
  `_check_prefix` cases with `_TABLE_CALC_PREFIXES`)

## WHAT

```python
def _shelf_ref(
    root: etree._Element, field: str, ds: etree._Element
) -> tuple[str, dict[str, Any], etree._Element] | None: ...   # ds_name parameter dropped

# field_refs.py
_TABLE_CALC_PREFIXES = frozenset({"pcto", "pcdf", "diff", "cum", "win", "rank", "rank_dense",
                                  "rank_modified", "rank_unique", "pctrank"})
def _check_prefix(field: str, prefix: str, allowed: Collection[str] = _PREFIX_TO_DERIVATION) -> None: ...
```

`_TABLE_CALC_PREFIXES` holds the prefixes Tableau writes in front of the base prefix for
its table calculation types (Tableau Help, "Quick table calculations" and "Table
calculation types"; Tableau knowledge — the sample workbook holds none, and the only
prefix the repo's tests read from a Tableau file is `pcto`):

| prefix | table calculation |
|---|---|
| `pcto` | percent of total |
| `pcdf` | percent difference (also year-over-year growth) |
| `diff` | difference |
| `cum` | running total (also YTD total) |
| `win` | moving calculation (moving average) |
| `rank`, `rank_dense`, `rank_modified`, `rank_unique` | rank, by its tie mode |
| `pctrank` | percentile |

Today reorder accepts any outer prefix and checks only the base. This list keeps every
table calculation type Tableau offers accepted, so no shelf Tableau writes is refused
that reorder takes today. Any other outer prefix is an unknown prefix, so
`foo:sum:Amount:qk` is refused although its base `sum` is known; a comment above
`_TABLE_CALC_PREFIXES` names the Tableau Help pages as its source. The other
writing tools need no change: they check the outermost prefix against
`_PREFIX_TO_DERIVATION` (step 3), which refuses `foo` and every table-calc form. The
tooltip checks no prefix.

## ALGORITHM

`_shelf_ref`:
```
target, info = _resolve_any_field(root, field, ds);  if info is None: return None
_check_prefix(field, info["base_prefix"])                     # the derivation's prefix
for outer in info["prefixes"][:-1]:                           # table-calc prefixes allowed here, nothing else
    _check_prefix(field, outer, _TABLE_CALC_PREFIXES)
if target is the Parameters datasource and not info["explicit"]:
    return f"[Parameters].{info['column_elem'].get('name')}", info, target   # kept as today
if info["number"]: info = {**info, qualified_name/qualified_ref with the number before the closing "]"}
return info["qualified_ref"], info, target
```

`tableau_set_axis`:
```
target, info = _resolve_any_field(root, params.field_name, ds)
if target is the Parameters datasource: raise ToolFailure(f"{field} is a parameter, not a field of the sheet.")
if info is None: raise (today's not-found)
_check_prefix(params.field_name, info["prefix"]);  then the measure check and _shelf_scope as today
```

## DATA

- Reorder still returns `(ref, info, datasource)`. `used` in the tool collects the
  dependencies per target datasource, as today.
- Reorder writes the datasource's internal name, also when the input gives its caption.
- `[ds].[Amount]` now goes on the shelf as `[ds].[sum:Amount:qk]`, the same as `Amount`.

## TESTS

`tests/tools/test_field_refs_shelves.py` (workbook from `tests/two_datasources.py`).

`tableau_reorder_shelves` on `Blend`:
- `[federated.a].[none:Region:nk]` and `[federated.b].[sum:Amount:qk]` on Rows → both
  references exactly; dependencies under both datasources with the `column-instance`
  names `[none:Region:nk]` and `[sum:Amount:qk]`.
- `[Plan].[sum:Amount:qk]` (caption) → written as `[federated.b].[sum:Amount:qk]`.
- Table-calc forms, each keeping its instance name with the derivation of `sum`:
  `pcto:sum:Amount:qk`, `[federated.b].[pcto:sum:Amount:qk]`,
  `[federated.a].[pcto:sum:Amount:qk:2]` (written with `:2`).
- Parametrized over every prefix in `_TABLE_CALC_PREFIXES`:
  `[federated.a].[<prefix>:sum:Amount:qk]` through `tableau_reorder_shelves` is written
  exactly, with the `column-instance` name `[<prefix>:sum:Amount:qk]` and derivation
  `Sum`.
- `[federated.a].[sum:Ratio: A.B:qk]`, whose name holds `:` and `.`, is accepted. Today
  reorder refuses it because it reads only the last three parts.
- `[nope].[Amount]` → unknown datasource; unchanged.
- `foo:Amount:qk` → unknown prefix; unchanged.
- `foo:sum:Amount:qk` and `[federated.b].[foo:sum:Amount:qk]` (an unknown outer prefix
  before a known base) → unknown prefix `foo`; unchanged.
- `[federated.a].[:Measure Names]` → not found; unchanged.
- `[Parameters].[Parameter 1]` stays as written (the existing
  `test_reorder_shelves_keeps_parameter_ref` keeps passing).

`tableau_set_axis` on `Blend`:
- `field_name='[federated.b].[sum:Amount:qk]'` with `fixed_range_min` writes the
  `space` encoding with that field. Today it says "on neither Rows nor Columns".
- `[nope].[…]` → unknown datasource.
- `[Parameters].[Parameter 1]` → error.
- `pcto:sum:Amount:qk` → unknown prefix.
- `Amount` on `Sheet 1` works as today.

Existing tests in `tests/tools/test_worksheets_modify.py`, `tests/tools/test_formatting.py`
and `tests/schema_cases/cases_worksheets.py` keep passing.

Slow or integration tests: none.
