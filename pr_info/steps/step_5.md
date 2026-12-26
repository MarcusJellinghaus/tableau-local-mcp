# Step 5: Indirect uses

## LLM prompt

Read `pr_info/steps/summary.md` and this file. Implement step 5 only: `_find_uses` in
`src/tableau_local_mcp/field_uses.py` also returns the indirect uses, found through the
same scan. Write the tests first, then the code. Update the `field_uses.py` bullet in
`docs/architecture/architecture.md`. One commit.

## WHERE

- `src/tableau_local_mcp/field_uses.py`
- `tests/test_field_uses.py`
- `docs/architecture/architecture.md`

## WHAT

`_find_uses` keeps its signature; a private helper
`_indirect(refs: list[_Ref], start: list[_Ref], target: etree._Element) -> list[_Use]`.

`_Use` gets its last two fields here, the first step that reads them:

```python
    direct: bool = True
    via: str = ""        # indirect only
```

## ALGORITHM

```
queue = [r.field of the direct uses with role "use" and a field]; seen = {target, *queue}
while queue: field = pop; f = _field_of(ds of field, field); key = (ds name, f.name); via = f.caption
    accepted = _accepted_owners(ds of field, f)      # the step 3 helper, not a copy
    for r in refs with r.key == key, r.owner in accepted, role "use":
        if r.field is None: indirect.append(replace(r.use, direct=False, via=via))
        elif r.field not in seen: seen.add(r.field); queue.append(r.field)
return direct + indirect without repeats
```

The scan runs once per `_find_uses` call; the walk only reads its result.

## DATA

Indirect `_Use` entries have `direct=False` and `via` = caption of the field the place
uses itself.

## TESTS

`tests/test_field_uses.py`:

- Two levels: Amount → Net → Net2; sheet N1 shows Net, N2 shows Net2. Amount's indirect
  uses: N1 via Net, N2 via Net2.
- A cycle (A uses B, B uses A) ends.
- A set and a field share the name `[Region]`; the set is built on Amount, sheet S
  shows `[io:Region:nk]`, sheet F shows `[none:Region:nk]`. Amount's indirect uses
  include S via Region, not F.
- A combined-field `<group>` Combined built on Category (no set, no field of the same
  name); formula C2 has the formula `[federated.x].[none:Combined:nk]` and sheet K shows
  C2. Category's indirect uses include K via C2 (the `none:` instance, owner `field`,
  is accepted for the group).
- A sheet that uses the field directly and through a formula keeps both entries (the
  tool drops the indirect one).

Slow or integration tests: none.
