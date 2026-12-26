# Step 9 — Tooltip: own datasource first, long form checked

## LLM prompt

> Read `pr_info/steps/summary.md`, issue #106 (the tooltip rows and the tooltip bullet
> under "Lookup") and this file. Implement step 9 only: tests first, then the changes in
> `tools/tooltips.py`. The tooltip must not refuse valid references: no prefix check, and
> sets and `<local-name>` fields count as fields. One commit.

## WHERE

- `src/tableau_local_mcp/tools/tooltips.py`: `_resolve_field_ref`, `_build_tooltip_xml`, `tableau_set_tooltip`
- `tests/tools/test_field_refs_tooltip.py` (new)

## WHAT

```python
def _resolve_field_ref(simple_name: str, root: etree._Element, own: etree._Element | None) -> str: ...
def _build_tooltip_xml(tooltip_lines: list[dict[Any, Any]], root: etree._Element, own: etree._Element | None) -> etree._Element: ...
```

`tableau_set_tooltip`:
- `own` is `_find_ws_datasource(root, ws)[0]`;
- it is None when the workbook has no datasource besides Parameters, and the search order
  is then today's;
- `own` is computed before `_build_tooltip_xml`, so nothing changes on an error.

## ALGORITHM

```
inner = simple_name[1:-1].strip()                      # without < >
named, part = _split_field_input(root, inner, own) if own is not None else (None, inner)   # unknown ds raises
if named is None:                                       # <Amount>, <[Amount]>, <sum:Amount:qk>
    for ds in [own] + other non-Parameters datasources in document order (own skipped the second time):
        info = _resolve_field_full(inner, ds, name(ds));  if info: return f"<{info['qualified_ref']}>"
    return simple_name                                   # may be a Tableau placeholder
info = _resolve_field_full(part, named, named.get("name", ""))
is_params = named.get("name") == "Parameters"
if info is not None and not info["explicit"] and not is_params:   # <[ds].[Amount]>: the same as <Amount>
    return f"<{info['qualified_ref']}>"
# Parameters skip that branch: <[Parameters].[Parameter 1]> stays as written, as today
# (a qualified_ref would add a derivation, e.g. [Parameters].[usr:Parameter 1:qk])
if is_params or _has_physical_fields(named):
    candidates = [part] + [q.name if chain reading else _escape_name(q.name) for q in _qualifier_readings(part)]
    # part is e.g. "[sum:Amount:qk]": its reading name is plain "Amount" -> "[Amount]"
    if no _match(_known_fields(named), c) for any c: raise ToolFailure(f"Unknown field {part} in datasource '{label}'.")
return f"<{_escape_name(named.get('name', ''))}.{part}>"   # explicit prefix:name:suffix, sets, <local-name> fields: internal datasource name, field part as given
```

## HOW

- Import `_split_field_input` from `field_refs`, `_qualifier_readings` and
  `_escape_name` from `formula_text`, and `_known_fields`, `_match` and
  `_has_physical_fields` from `formula_fields`.
- The early return `if simple_name.startswith("<[") and "].[" in simple_name` goes.
- `_resolve_field_full` stays error-free, so a reference that names no field keeps
  today's behaviour: the search goes on, and in the end the text stays as written.

## DATA

The `run.text` of each segment, with every `<…>` replaced by the returned text.

## TESTS

`tests/tools/test_field_refs_tooltip.py` (workbook from `tests/two_datasources.py`):
- `<Amount>` on `Sheet 2` → `<[federated.b].[sum:Amount:qk]>`; on `Sheet 1` →
  `<[federated.a].[sum:Amount:qk]>`.
- `<[Amount]>` resolves as today; `<Nope>` stays `<Nope>`.
- `<[Plan].[sum:Amount:qk]>` → `<[federated.b].[sum:Amount:qk]>`.
- `<[federated.a].[Amount]>` → `<[federated.a].[sum:Amount:qk]>`, the same as `<Amount>`
  on `Sheet 1`.
- `<[federated.a].[attr:Region:nk]>` is accepted unchanged (`attr:` has no derivation).
- `<[nope].[sum:Amount:qk]>` → `Unknown datasource [nope] in [nope].[sum:Amount:qk].`;
  nothing written.
- `<[federated.a].[sum:Nope:qk]>` → an error naming the field; nothing written.
- `<[federated.a].[Set 1]>` (a set) and a `<local-name>` field are accepted.
- A datasource without physical fields: the long form with an unknown field is accepted.
- The set, the `<local-name>` field and the datasource without physical fields are added
  to a local copy of the shared workbook XML in this test file (string replace), so
  the other steps' tests stay unaffected.
- `<[Parameters].[Parameter 1]>` is written exactly as `<[Parameters].[Parameter 1]>`,
  without a derivation prefix.

Existing tests in `tests/tools/test_tooltips.py` keep passing.

Slow or integration tests: none.
