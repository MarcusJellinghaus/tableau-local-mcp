# Step 5 — Action field mappings: one datasource per side, captions in `field-captions`

## LLM prompt

> Read `pr_info/steps/summary.md`, issue #106 and this file. Implement step 5 only: tests
> first, then the change in `tools/actions.py`. One commit.

## WHERE

- `src/tableau_local_mcp/tools/actions.py`: `_mapping_pairs` and its caller in `tableau_add_action`
- `tests/tools/test_field_refs_writing.py` (add the action tests; or a new file
  `tests/tools/test_field_refs_actions.py` when the first one would exceed 600 lines)

## WHAT

```python
def _mapping_pairs(
    root: etree._Element, field_mappings: dict[Any, Any], sources: list[str], targets: list[str]
) -> tuple[list[tuple[str, str]], list[str]]: ...
```

## HOW

- Source fields are resolved with
  `_resolve_sheet_field(root, source_field, src_ds, ds_param=False)` and target fields
  with `_resolve_sheet_field(root, target_field, tgt_ds, ds_param=False)`; the tool has
  no `datasource_name`. The not-found messages stay.
- The second return value lists each source field's caption, in mapping order:
  `column_elem.get("caption")`, else `_unbracket` of its name.
- `tableau_add_action` passes `captions or None` to `_add_command` instead of
  `list(params.field_mappings or {}) or None`.

## ALGORITHM

```
check keys/values are strings (as today); src_ds, tgt_ds = _side_datasource(...)
for source_field, target_field in mappings:
    source = _resolve_sheet_field(root, source_field, src_ds, ds_param=False) or raise not found
    target = _resolve_sheet_field(root, target_field, tgt_ds, ds_param=False) or raise not found
    pairs.append((source["qualified_ref"], target["qualified_ref"])); captions.append(caption(source))
return pairs, captions
```

## DATA

`(pairs, captions)`.

## TESTS

Use `tests/two_datasources.py` (dashboard `Dash`, `Sheet 1` on Sales, `Sheet 2` on Plan):
- The mapping `{"[federated.a].[none:Region:nk]": "[federated.b].[Amount]"}` from Sheet 1
  to Sheet 2 writes each side's reference with its own datasource, never doubled.
- A source given with `[federated.b]` → `belongs to 'Plan', not 'Sales'.`, without
  "Set datasource_name."; nothing written.
- `[nope].[…]` on either side → unknown datasource; nothing written.
- `foo:Amount:qk` → unknown prefix.
- `field-captions` holds the source field's caption (`Region`, `Cost` for
  `[Calculation_9]`), not the raw input.

Existing action tests keep passing; adapt any test that asserted the raw input in
`field-captions`.

Slow or integration tests: none.
