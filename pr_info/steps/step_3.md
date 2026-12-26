# Step 3: field mappings for filter actions

## LLM prompt

Read `pr_info/steps/summary.md` and this file, then implement Step 3 only. Steps 1–2 are done.
Tests first (they must fail before the change), then the code, then all project checks pass.
One commit.

## Goal

A filter action with `field_mappings` writes one `<link>` before `<command>` that holds both the
source and the target field of every pair. Unknown fields, non-string keys or values, and sheets of
one side using different datasources are errors, checked before the tree changes.

## WHERE

- `src/tableau_local_mcp/action_xml.py`: `_side_datasource`, `_mapping_expression`.
- `src/tableau_local_mcp/tools/actions.py`: mapping checks and the filter branch of the builder,
  docstring (`<link>` before `<command>`).
- `tests/tools/test_actions.py`.

## WHAT

```python
def _side_datasource(root: etree._Element, sheets: list[str]) -> tuple[etree._Element, str]:
    """The one datasource the sheets use (_find_ws_datasource per sheet).
    Raises ValueError when they use different datasources."""

def _mapping_expression(dashboard: str, pairs: list[tuple[str, str]]) -> str:
    """tsl:<quote(dashboard)>?<quote(target_ref)>~s0=<<source_ref>~na>, pairs joined with "&".
    pairs = (source qualified_ref, target qualified_ref); quote = urllib.parse.quote(…, safe="")."""
```

## HOW

- In `tableau_add_action`, after the existing checks and before `_new_action`:
  - every key and value of `field_mappings` must be `str` → else `Error`;
  - `src_ds, src_name = _side_datasource(root, sources)`, same for targets (`ValueError` → `Error`);
  - each pair: `_resolve_field_full(key, src_ds, src_name)` and
    `_resolve_field_full(value, tgt_ds, tgt_name)`; `None` → `Error: Field 'X' not found in …`.
- Writing: `_add_link(action, action_name, _mapping_expression(db_name, pairs))` before
  `_add_command(..., field_captions=list(field_mappings))` (`special-fields` is then omitted).
- The `AddActionInput.field_mappings` type stays `dict[Any, Any] | None` (it is in the snapshot).

## ALGORITHM

```
pairs = []
for source_field, target_field in field_mappings.items():
    s = _resolve_field_full(source_field, src_ds, src_name); t = _resolve_field_full(target_field, tgt_ds, tgt_name)
    if s is None or t is None: return "Error: Field … not found …"
    pairs.append((s["qualified_ref"], t["qualified_ref"]))
expression = _mapping_expression(db_name, pairs)
```

## DATA

For dashboard `D`, `{"Region": "Order Date"}` on `federated.sales`:
`tsl:D?%5Bfederated.sales%5D.%5Bnone%3AOrder%20Date%3Aok%5D~s0=<[federated.sales].[none:Region:nk]~na>`
(lxml escapes `<`, `>` and `&` in the attribute).

## TESTS

`tests/tools/test_actions.py`:

- one mapping: `schema_errors == []`; `<link>` precedes `<command>`; `expression` equals the value
  above; `field-captions` = `Region`; no `special-fields` param.
- two mappings: both pairs in one `expression`, joined with `&`; one `<link>`.
- dashboard name with a space (`My Dash`): expression starts with `tsl:My%20Dash?`.
- unknown source field, unknown target field → `Error`, cached tree unchanged.
- non-string key or value (e.g. `{"Region": 1}`) → `Error`.
- target sheets on different datasources → `Error` (add a second datasource and a worksheet on it
  to the fixture workbook in the test, and place that worksheet on dashboard `Dash`, so the test
  reaches the `_side_datasource` check and not the "not on dashboard" error).
- empty mapping `{}` → no error, `special-fields=all` as without mappings.

Slow or integration tests: none.
