# Step 3: `tableau_modify_worksheet` joins new fields with an axis to the end of the shelf

## WHERE

- `src/tableau_local_mcp/xml_helpers.py`: `_build_shelf` gets `current` and `table`
- `src/tableau_local_mcp/tools/worksheets_modify.py`: the shelf loop of
  `tableau_modify_worksheet` (replaces the temporary call of step 2 and the comment
  "A nested shelf (a / b) becomes ((a / b) / c)")

## WHAT

```python
# Fields Tableau gives an axis though their stored name has no "qk"
_AXIS_NAMES = ("[Multiple Values]", "[Latitude (generated)]", "[Longitude (generated)]")

def _build_shelf(
    fields: list[tuple[str, bool]],
    current: str = "",
    table: etree._Element | None = None,
) -> str:
    """...With ``current`` (the stored shelf text) only its end changes: leading fields
    with an axis join its last field when that has one (``_is_continuous`` on ``table``,
    or one of ``_AXIS_NAMES``); the rest is nested after the shelf."""
```

## HOW

- `xml_helpers.py` imports `_CHAIN_RE` from `formula_text`. Never split the shelf text on
  ` / ` or ` + `.
- In modify, the loop body becomes:
  ```python
  current = shelf_el.text.strip() if shelf_el.text else ""
  # Fields with an axis join a last field with one: (D / A) + C gives (D / (A + C))
  pairs = [(str(i["qualified_ref"]), i["ci_type"] == "quantitative") for i in infos]
  shelf_el.text = _build_shelf(pairs, current, table)
  ```
  Name the list `pairs`, not `fields`: `fields` is already the `list[str]` loop variable
  of the resolve loop above, and strict mypy rejects the redefinition.
  The import line of `xml_helpers` stays as it is.
- `worksheets_modify.py` must stay at 600 lines or fewer after formatting. If it is over,
  shorten comments inside `tableau_modify_worksheet`. If it is still over, write one line
  to `pr_info/.blocked.txt` and stop.

## ALGORITHM

```
if not current: return _build_shelf(fields)
lead = leading fields with an axis; rest = the fields after them
last = last match of _CHAIN_RE in current
if lead and last and (last.group().endswith(_AXIS_NAMES) or (table is not None and _is_continuous(table, last.group()))):
    joined = " + ".join(refs of lead)
    current = insert " + joined" after last if current[:last.start()].rstrip().endswith("+")
              else replace last with "(last + joined)"
else: rest = fields
if not rest: return current
if current is not one term: current = "(" + current + ")"
return _build_shelf([(current, False), *rest])
```

`current` is one term when `_CHAIN_RE.fullmatch` matches it, or when it starts with `(`
and that bracket closes at its last character (count `(` and `)` only outside
`_CHAIN_RE` matches, so brackets inside field names don't count). Stored text without
outer brackets (`A + B`, Tableau's crossing form `D * A`) is wrapped before nesting, so
`A + B` + E gives `((A + B) / E)`, not `(A + B / E)`. That `(A + B / E)` would read as
`A + (B / E)` in Tableau is analytical: not checked in Tableau.

## DATA

Returns the new shelf text. Examples (A, B, C with an axis; D, E without):
`A`+C → `(A + C)`; `(D / A)`+C → `(D / (A + C))`; `(D / (A + B))`+C → `(D / (A + B + C))`;
`(A + B)`+C → `(A + B + C)`; `A + B`+C → `A + B + C`; `(D / A)`+C,E → `((D / (A + C)) / E)`;
`(D / E)`+B,C → `((D / E) / (B + C))`; `(A / D)`+C → `((A / D) / C)`;
`(A / D)`+E → `((A / D) / E)` (today's output); `A + B`+C,E → `((A + B + C) / E)`;
`D * A`+E → `((D * A) / E)`.

## TESTS

Write first, then implement.

- `tests/test_xml_helpers_shelf.py` (created in step 2): one parametrized test with `current` and an empty
  `<table/>` (the type then comes from the `qk` suffix), covering every DATA example
  (including `A + B` + C, E → `((A + B + C) / E)`), plus:
  - Tableau's crossing form `D * A` + C → `D * (A + C)`
  - a name holding `(` or `)` in a stored bracketed shelf plus E → not wrapped twice
  - a discrete measure at the end, `(D / [ds].[sum:A:ok])` + C → nested
  - `[ds].[Multiple Values]` and `[ds].[Latitude (generated)]` at the end, not
    declared → joined
  - names holding ` / ` and ` + ` at the end of the stored text → joined correctly
- `tests/test_xml_helpers_shelf.py`: one test where the table's
  `<datasource-dependencies datasource='ds'>` declares `[Calc]` as a `column` with
  `type='quantitative'`, and the stored `(D / [ds].[Calc])` + C → `(D / ([ds].[Calc] + C))`.
- `tests/tools/test_shelf_axes.py` on `BASE_TWB`, worksheet `Sheet 2` (its rows hold
  `[federated.sales].[none:Order Date:ok]`, written OD below; Sheet 1's rows hold
  Region):
  - modify add_rows `["Amount"]`, then add_rows `["Profit Ratio"]` →
    `(OD / (Amount + Profit Ratio))`
  - the same with one more call, add_rows `["Region"]` → `((OD / (Amount + Profit Ratio)) / Region)`
  - on `(OD / Amount)`, one call add_rows `["Profit Ratio", "Region"]` →
    `((OD / (Amount + Profit Ratio)) / Region)`
  - one call with `clear_cols=True` and add_cols `["Amount", "Profit Ratio"]` (both
    sheets' cols hold `[sum:Amount:qk]`; the clear runs before the add, so the shelf is
    empty) → `(Amount + Profit Ratio)`
- Existing `tests/tools/test_worksheets_modify.py::test_add_rows_to_nested_shelf_nests_again`
  passes unchanged (Order Date there is discrete).
- Slow or integration tests: none.

## LLM prompt

Read `pr_info/steps/summary.md` and `pr_info/steps/step_3.md`. Implement step 3 only,
test first: add the `current` cases to `tests/test_xml_helpers_shelf.py` and the modify cases
to `tests/tools/test_shelf_axes.py`, then add `current` and `table` to `_build_shelf` and
use them in `tableau_modify_worksheet`. Keep `worksheets_modify.py` at 600 lines or
fewer. Run the project's checks and make one commit.
