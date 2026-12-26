# Step 4: Indirect uses

## LLM prompt

Read `pr_info/steps/summary.md` and this file. Implement step 4 only: `_find_uses` in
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

## ALGORITHM

```
queue = [r.field of the direct uses with role "use" and a field]; seen = {target, *queue}
while queue: field = pop; key = (ds name of field, field name); via = caption of field
    for r in refs with r.key == key, r.owner != "set" unless field is a group, role "use":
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
- A sheet that uses the field directly and through a formula keeps both entries (the
  tool drops the indirect one).

Slow or integration tests: none.
