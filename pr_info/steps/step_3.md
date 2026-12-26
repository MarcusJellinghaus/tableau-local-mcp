# Step 3: refuse a formula that makes the field refer to itself

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_3.md`) of issue
#116. Steps 1 and 2 added `tableau_modify_calculated_field` with copy updates. Write the tests
first, then the code. One commit.

## WHERE

- `src/tableau_local_mcp/formula_fields.py`: add `_self_reference_chain` and its helper
  `_ref_keys` (about 50 lines; the file has about 450 of 600)
- `src/tableau_local_mcp/tools/calc_fields.py`: call it in `tableau_modify_calculated_field`
  right after `_resolve_formula`, before anything is set

## WHAT

```python
_REF_ATTRS = ("formula", "column", "level", "expression")

def _ref_keys(
    tables: dict[str, dict[str, _Field]], ds_name: str, text: str
) -> list[tuple[str, str]]:
    """Return (ds name, stored name) of every reference in text that names a known field."""

def _self_reference_chain(
    root: etree._Element, ds: etree._Element, name: str, formula: str
) -> list[str] | None:
    """Return the captions from the field back to itself when ``formula`` leads to it."""
```

## HOW

- Called with the resolved new formula and the field's internal name. `_resolve_formula` accepts
  a reference to the field itself, so the search must find it.
- `tables` is built once per call: `{d.get("name", ""): {f.name: f for f in _known_fields(d)}}`
  for every `./datasources/datasource` except `Parameters` (parameter formulas are values). No
  `_stored_field` per reference: it rebuilds the field list each time and returns no datasource.
- A field's texts: `[e.get(a) for e in field.elem.iter("calculation", "groupfilter") for a in
  _REF_ATTRS if e.get(a)]` — calculated fields and bins (`formula`), groups (`column`), sets
  (`level`, `expression` of nested `<groupfilter>`).
- In `_ref_keys`: `_split_formula` in `try`; a `ToolFailure` gives `[]`, so an unrelated broken
  formula doesn't block the change.
- In the tool:
  `chain = _self_reference_chain(root, ds, col.get("name", ""), resolved)` →
  `raise ToolFailure(f"'{caption}' can't refer to itself: {' → '.join(chain)}.")`.

## ALGORITHM

```
_ref_keys: for each ("ref", ref) piece of _split_formula(text):
  if ref in tables[ds_name]: key (ds_name, ref)
  elif len(_chain_names(ref)) > 1: other = _unbracket(first); rest = ".".join(others)
       if rest in tables.get(other, {}): key (other, rest)   # own prefix too: ds not skipped

_self_reference_chain:
  tables = ...; target = (ds name, name); queue = deque([(ds name, [formula], [caption of target])])
  visited = set()
  while queue: ds_name, texts, path = popleft
    for key in keys of all texts: field = tables[key[0]][key[1]]
      if key == target: return path + [field.caption]
      if key not in visited: visited.add(key); queue.append((key[0], field texts, path + [field.caption]))
  return None
```

## DATA

- Returns e.g. `["Net Amount", "Commission", "Net Amount"]`; `["Net Amount", "Net Amount"]`
  for a direct self-reference; None when there is none.
- Error: `'Net Amount' can't refer to itself: Net Amount → Commission → Net Amount.`

## TESTS

New `tests/tools/test_calc_field_cycles.py`, through the tool; each refusal asserts the cached
workbook is unchanged and the message names the chain:

- Direct: `Net Amount` → `[Net Amount] * 2`.
- Through a second field: `Commission` uses `Net Amount`; `Net Amount` → `[Commission] * 2`.
- Through a reference with the field's own datasource prefix
  (`[federated.….].[Calculation_1]` stored in another field's formula).
- Through a bin, a group and a set built on the field.
- Through a field of another datasource that refers back to it.
- A workbook with an unrelated cycle (two other fields referring to each other): the change
  works and the call returns.
- An unrelated field with a broken stored formula (unclosed bracket): the change works.
- A long chain (e.g. 200 fields each using the previous one) ends without recursion errors.

Slow or integration tests: none.
