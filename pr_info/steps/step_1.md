# Step 1: Reference reading helpers

## LLM prompt

Read `pr_info/steps/summary.md` and this file. Implement step 1 only: create
`src/tableau_local_mcp/field_uses.py` with the reading helpers below, its tests, its
layer in `.importlinter` and its line in `docs/architecture/architecture.md`. Write the
tests first, then the code. One commit.

## WHERE

- New: `src/tableau_local_mcp/field_uses.py`
- New: `tests/test_field_uses.py`
- `.importlinter`: layer line `action_describe` becomes `action_describe | field_uses`.
- `docs/architecture/architecture.md`: a bullet for `field_uses.py` in the core list
  (what it holds, grows in later steps) and `field_uses` → `formula_fields`,
  `field_refs`, `xml_helpers`, `formula_text` in the import line.

## WHAT

```python
def _chains(text: str, *, formula: bool) -> list[str]: ...
def _all_fields(ds: etree._Element) -> list[_Field]: ...
def _field_names(root: etree._Element) -> dict[str, set[str]]: ...
def _instance_columns(root: etree._Element) -> dict[tuple[str, str], tuple[str, str]]: ...
def _resolve_chain(
    root: etree._Element,
    chain: str,
    own: etree._Element | None,
    names: dict[str, set[str]],
    instances: dict[tuple[str, str], tuple[str, str]],
) -> tuple[str, str, str] | None: ...
```

## HOW

Imports: `urllib.parse.unquote`; `_split_formula`, `_CHAIN_RE`, `_chain_names`,
`_escape_name`, `_is_name_chain`, `_qualifier_readings` from `formula_text`;
`_stored_parts` from `field_refs`; `_known_fields`, `_Field` from `formula_fields`.

## ALGORITHM

`_chains`: for `t` in (text, unquote(text)) without repeats: if `formula`, try
`_split_formula(t)` and keep the `ref` pieces; on `ToolFailure`, or when not a formula,
`_CHAIN_RE.findall(t)`. Return the chains deduplicated in order.

`_all_fields`: `_known_fields(ds)` plus a `_Field` (name, caption or unbracketed
name, element) for every direct `<group>` child whose element isn't in it (a set
named like a field, which `_known_fields` drops). The one place this list is built:
`_field_names`, `_field_of` (step 2), `_accepted_owners` (step 3) and `_targets` in
the tool (step 6) call it.

`_field_names`: per top-level datasource name: `{f.name for f in _all_fields(ds)}`.

`_instance_columns`: `(ds name, instance name) -> (column, derivation)` from every
`datasource-dependencies/column-instance` (ds = the deps' `datasource`) and every
`column-instance` directly in a top-level datasource.

`_resolve_chain`:
```
ds, rest = _stored_parts(root, own if own is not None else root, chain)
if ds is root: return None                      # bare chain without a context datasource
ds_name = ds.get("name")                         # names and instances are keyed by name
if rest in names[ds_name]: return ds_name, rest, "both"
if (ds_name, rest) in instances: col, der = ...; return ds_name, col, "set" if der == "InOut" else "field"
for r in _qualifier_readings(rest): name = r.name if _is_name_chain(r.name) else _escape_name(r.name)
    if name in names[ds_name]: return ds_name, name, "set" if r.prefixes[0] == "io" else "field"
return None
```

## DATA

- `_resolve_chain` returns `(ds name, stored name, owner)`, owner in `field`, `set`,
  `both`; None for anything that is no field.

## TESTS

`tests/test_field_uses.py` (small XML built with `etree.fromstring`):

- `[Order]` is not found in `DATENAME('weekday', [Order Date])`.
- A name in a formula comment or string is no chain; the same text read as non-formula
  (a title with an apostrophe) still finds `[ds].[sum:Amount:qk]`.
- A broken formula (unclosed quote) falls back and finds its bracketed names.
- `[Parameter 10]` doesn't resolve to `[Parameter 1]`.
- Percent-encoded `%5BOrder%20Date%5D` is found; a Measure Names member in quotes is
  found.
- Instance lookup through `column-instance`; fallback readings for `cum:sum:Amount:qk`,
  `pcto:sum:Amount:qk`, `sum:Amount:qk:2` and the object-id column.
- `io:Region:nk` → owner `set`; `none:Region:nk` → `field`; `[Region]` → `both`.
- A bare chain with `own=None` → None.
- `_all_fields` of a datasource with a column `[Region]` and a set `[Region]` returns
  both elements; without a shared name it equals `_known_fields`.

Slow or integration tests: none.
