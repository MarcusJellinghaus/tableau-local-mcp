# Step 2: `_build_shelf` joins neighbouring fields with an axis

Create and reorder write `(Region / (Amount + Profit Ratio))`; the combo chart keeps
nesting its dimensions. Modify keeps today's output in this step (step 3 changes it).

## WHERE

- `src/tableau_local_mcp/xml_helpers.py`: `_build_shelf`
- `src/tableau_local_mcp/tools/worksheets_create.py`: rows and cols of
  `tableau_create_worksheet`
- `src/tableau_local_mcp/tools/worksheets_modify.py`: `tableau_reorder_shelves`, and the
  call in `tableau_modify_worksheet` (adapted to the new signature only)
- `src/tableau_local_mcp/tools/worksheets_combo.py`: Columns of
  `tableau_create_combo_chart`

## WHAT

```python
def _build_shelf(fields: list[tuple[str, bool]]) -> str:
    """Join (ref, has_axis) pairs as Tableau writes a shelf.

    Neighbouring fields with an axis (continuous fields) are joined with " + ", one axis
    each; every other field is nested with " / ". A single term is written as it is.
    """
```

## HOW

- create: `[(resolved[f]["qualified_ref"], resolved[f]["ci_type"] == "quantitative") for f in params.rows if f in resolved]`, same for cols.
- reorder: `refs.append((ref, info["ci_type"] == "quantitative"))`; the annotation of
  `shelves` becomes `list[tuple[str, list[tuple[str, bool]]]]`. A numeric parameter gets
  `ci_type` "quantitative" from its column, so it joins a measure.
- combo: `_build_shelf([(d["qualified_ref"], False) for d in dims]) or None`, with a short
  comment: the dimensions on Columns stay nested, also continuous dates.
- modify (temporary, keeps today's output):
  `_build_shelf([(r, False) for r in ([current, *refs] if current else refs)])`.
  Don't add lines to `worksheets_modify.py` (597 lines, CI fails above 600).
- Update the docstring of `_build_shelf`; it no longer says "nests only".

## ALGORITHM

```
terms = []
for each group of neighbouring fields (itertools.groupby on has_axis):
    if the group has an axis and holds several refs: terms.append("(" + " + ".join(refs) + ")")
    else: terms.extend(refs)
return "" if no terms, terms[0] if one term, else "(" + " / ".join(terms) + ")"
```

## DATA

Returns the shelf text; `""` for no fields, so callers keep `or None`.

## TESTS

Write first, then implement.

- New `tests/test_build_shelf.py`, one parametrized test of `_build_shelf`. With
  `A`, `B` refs ending in `:qk` (axis) and `D`, `E` dimensions:
  - `[]` → `""`; `[A]` → `A`; `[A, B]` → `(A + B)`; `[A, A]` → `(A + A)`
  - `[D, A, B]` → `(D / (A + B))`; `[A, D]` → `(A / D)`; `[D, E]` → `(D / E)`
  - `[A, D, B]` → `(A / D / B)` (order kept, only neighbours joined)
  - names holding ` / ` and ` + ` (`[ds].[sum:A / B:qk]`, `[ds].[none:C + D:nk]`) come
    out unchanged
- New `tests/tools/test_shelf_axes.py` on `BASE_TWB` (`schema_cases.schema_case`,
  fixtures `write_twb` and `run_tool`):
  - create, rows `["Region", "Amount", "Profit Ratio"]` →
    `([federated.sales].[none:Region:nk] / ([federated.sales].[sum:Amount:qk] + [federated.sales].[usr:Calculation_1:qk]))`
  - create, the same on cols
  - create, rows `["Amount", "Profit Ratio"]` → one pair of brackets
  - create, the same measure twice → joined with ` + `
  - create, discrete measure `sum:Amount:ok` next to `Amount` → nested
  - create, continuous date `tmn:Order Date:qk` next to `Amount` → joined
  - reorder, rows `["Amount", "Threshold"]` →
    `([federated.sales].[sum:Amount:qk] + [Parameters].[Parameter 1])`
  - combo, dimensions `["tmn:Order Date:qk", "tyr:Order Date:qk"]` → Columns nested
    with ` / `
- `tests/tools/test_measure_prefixes.py::test_reorder_shelves_sums_row_level_and_notes_correction`:
  `({_NET} / {_NET})` becomes `({_NET} + {_NET})`.
- Existing `tests/tools/test_worksheets_modify.py::test_add_rows_to_nested_shelf_nests_again`
  passes unchanged.
- Slow or integration tests: none.

## LLM prompt

Read `pr_info/steps/summary.md` and `pr_info/steps/step_2.md`. Implement step 2 only,
test first: write `tests/test_build_shelf.py` and `tests/tools/test_shelf_axes.py` as
listed, update the `(NET / NET)` test, then change `_build_shelf` to take
`(ref, has_axis)` pairs and update create, reorder, combo and the temporary modify call.
If a typed date form listed for the combo test doesn't resolve, use two other
continuous date parts the resolver accepts. Run the project's checks and make one commit.
