# Step 3: Special references in the scan

## LLM prompt

Read `pr_info/steps/summary.md`, `pr_info/steps/step_2.md` and this file. Implement
step 3 only in `src/tableau_local_mcp/field_uses.py`: the set/field owner rule, caption
references and placeholders, custom SQL, Measure Names members, `slices` and nested
worksheets. Write the tests first, then the code. Update the `field_uses.py` bullet in
`docs/architecture/architecture.md`. One commit.

## WHERE

- `src/tableau_local_mcp/field_uses.py`
- `tests/test_field_uses.py`
- `docs/architecture/architecture.md`

## WHAT

No new public signature: `_scan` records more references and `_find_uses` (step 2)
gets the owner check and the caption references.

## Rules added to the scan

- Set/field owner: `_Ref` gets the field `owner: str` (`field`, `set`, `both`; first
  read here) and keeps the owner `_resolve_chain` gives; `param name='target-group'`
  of a set action → owner `set`. Caption references get owner `both`.
- Captions are no references, with two exceptions, both caption references
  (`key=None`): `param name='field-captions'` (split at `,`) and plain `<Caption>`
  placeholders (`<([^<>\[\]]+)>`) in an action's `link`. The placeholder regex runs on
  the raw and the percent-decoded link text, as `_chains` does, so `%3CRegion%3E` is
  found too.
- Custom SQL: inside `<connection>`, the text of `relation[@type='text']` is read; only
  chains whose first name is `[Parameters]` are kept. The rest of `<connection>` stays
  skipped.
- Member groupfilters of a filter on `[:Measure Names]`: the quotes are stripped and
  each member is reported as a `filter` use of the sheet. Step 4 changes this: when
  `_measure_values` returns measures for the sheet, they are reported as Measure Values
  instead.
- `<slices><column>` belongs to the sheet's filter: the place is `filter`, and the
  filter and its slice give one use.
- `<worksheet>` anywhere but directly under `<worksheets>` (stories hold nested ones) is
  skipped.

## ALGORITHM

```
_accepted_owners(ds, f):               # shared with the indirect walk (step 5)
    shared = a direct <group> of ds and a field that is no <group> (column, raw
             connection column, metadata-record) both have the stored name f.name
    if not shared: return {"field", "set", "both"}
    return {"set", "both"} if f.elem.tag == "group" else {"field", "both"}

_find_uses(root, ds, elem):
    f = _field_of(ds, elem); key = (ds name, f.name)
    accepted = _accepted_owners(ds, f)
    hits = [r.use for r in _scan(root) if r.field is not elem and
            ((r.key == key and r.owner in accepted) or (r.key is None and r.caption == f.caption))]
    return hits without repeats, in document order
```

The owner split only applies when a field and a set share the stored name. A group
that is no set (a combined field, an action group) and a set that no field shares its
name with accept every owner, so a `[none:Combined:nk]` instance (owner `field`) stays
a use.

## DATA

`_find_uses` returns `list[_Use]`, all direct uses (`direct`/`via` come in step 5).

## TESTS

`tests/test_field_uses.py`:

- Field and set `[Region]` (the issue's case): sheet A `[none:Region:nk]` on rows, B
  `[io:Region:nk]` on rows, C filter on bare `[Region]`, formula InRegion `[Region]`,
  set level `[Region]`. Field → rows A, filter C, formula InRegion, set Region; set →
  only rows B, filter C, formula InRegion (no use from the field's own `<column>`).
- A set action's `target-group` is a use of the set, not of the field.
- A combined-field `<group>` (no set, no field of the same name) with
  `[none:Combined:nk]` on rows of a sheet: that rows use is reported.
- Plain `<Region>` placeholder in a URL action; highlight `field-captions`.
- Custom SQL: `[Parameters].[Parameter 1]` found; `[dbo].[Orders]` no use.
- A Measure Names filter on a sheet without `[Multiple Values]` reports its member
  fields as `filter`.
- `<slices><column>` and the filter give one filter use.
- A worksheet nested in a story is skipped.

Slow or integration tests: none.
