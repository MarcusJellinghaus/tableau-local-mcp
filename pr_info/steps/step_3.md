# Step 3: the tooltip lookup reuses `_resolve_field_full`

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_3.md`: add this step's
> tooltip tests to `tests/tools/test_tooltips.py`, then replace the two search passes of
> `_resolve_field_ref` (`tooltips.py`) with a call to `_resolve_field_full` per datasource.
> Finish with one commit.

## WHERE

- `src/tableau_local_mcp/tools/tooltips.py`
- `tests/tools/test_tooltips.py`

## WHAT

Signature unchanged:

```python
def _resolve_field_ref(simple_name: str, root: etree._Element) -> str
```

## HOW

- `tooltips.py` imports `_resolve_field_full` from `tableau_local_mcp.xml_helpers`, next to
  `_insert_in_order`.
- The early return for an already qualified `<[ds].[field]>` stays.
- The docstring keeps the qualifier key and return forms. It now says the lookup is
  `_resolve_field_full`'s (direct columns first, no copies), and that an unknown name is returned
  unchanged.

## ALGORITHM

```
if simple_name is already "<[ds].[...]>": return it
clean = simple_name without "<", ">" and surrounding spaces
for ds in root.findall("datasources/datasource"), skipping name "Parameters":
    info = _resolve_field_full(clean, ds, ds.get("name", ""))
    if info: return f"<{info['qualified_ref']}>"
return simple_name
```

## DATA

Returns `str`: `<[ds].[prefix:name:suffix]>`, or `simple_name` unchanged.

## TESTS

`tests/tools/test_tooltips.py` (imports `COPIES_TWB` from `schema_cases.schema_case`), one
parametrized test
`test_tooltip_resolves_own_fields_only`. Each row runs `tableau_set_tooltip` on `COPIES_TWB`,
Sheet 1, `tooltip_lines=[{"segments": [{"text": <text>}]}]`. It checks the reply is not an error
and the tooltip run text in the cached workbook
(`//worksheet[@name='Sheet 1']//customized-tooltip//run/text()`):

| text | expected run text |
|------|-------------------|
| `<Threshold>` | `<Threshold>` (parameter copy only: plain text) |
| `<Goal>` | `<[federated.targets].[usr:Calculation_2:qk]>` (owner, not the copy) |
| `<Units>` | `<[federated.sales].[sum:Units:qk]>` (direct column before the connection column) |

The existing tooltip tests in the same file keep passing.

Slow or integration tests: none.
