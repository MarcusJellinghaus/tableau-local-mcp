# Step 2 — Lookup in one datasource: `_field_info`, new `_resolve_field_full`, `_ref_datasource` moved

## LLM prompt

> Read `pr_info/steps/summary.md`, issue #106 (sections "Names and prefixes" and
> "Lookup") and this file. Implement step 2 only: tests first, then the changes in
> `xml_helpers.py` and `formula_fields.py`, then the architecture doc. Callers outside
> these two modules don't change in this step. One commit.

## WHERE

- `src/tableau_local_mcp/xml_helpers.py`
- `src/tableau_local_mcp/formula_fields.py`: `_ref_datasource` moves out (use the
  `move_symbol` refactoring tool). `formula_fields` imports it from `xml_helpers`.
- `tests/test_field_lookup.py` (new)
- `docs/architecture/architecture.md`: the `xml_helpers.py` and `formula_fields.py` bullets

## WHAT

```python
def _field_info(
    col: etree._Element, ds_name: str,
    prefixes: tuple[str, ...] = (), suffix: str | None = None, number: str = "",
) -> dict[str, Any]: ...

def _resolve_field_full(simple_name: str, ds_elem: etree._Element, ds_name: str) -> dict[str, Any] | None: ...  # signature unchanged

def _ref_datasource(root: etree._Element, part: str, ref: str) -> etree._Element: ...  # moved unchanged
```

`_resolve_field_full` still never raises (the tooltip and `set_xml._member_datatype` call
it).

## ALGORITHM

`_resolve_field_full`:
```
text = simple_name.strip()
spellings = [text] + ([_unbracket(text)] if text is exactly one bracketed name else [])
for s in spellings:   col = match(ds, s, caption_first=True);   if col: return _field_info(col, ds_name)
for s in spellings:
    for q in _qualifier_readings(s):
        col = match(ds, q.name, caption_first=False)
        if col: return _field_info(col, ds_name, q.prefixes, q.suffix, q.number)
return None
```
`match`:
- goes over `_field_candidates(ds)`;
- one pass compares captions, one pass internal names, in the order `caption_first`
  says;
- ignores case and ` (Custom SQL Query)`, as today;
- an internal name matches as stored (`[a].[b]`) or `_unbracket`ed (columns with a role)
  or as it stands (raw columns).

`_field_info`:
```
field = col if col.get("role") else _field_column(col)
defaults: datatype 'table' -> cnt/qk; measure -> usr (calc) or sum / qk; dimension -> none / ok|nk
pfx = ":".join(prefixes or (default,)); sfx = suffix or default suffix
names = _chain_names(name) if name is a chain of >= 2 names else [name]
qualified_name = ".".join(names[:-1] + [_escape_name(f"{pfx}:{_unbracket(names[-1])}:{sfx}")])
```

## DATA

Info dict, keys as in the summary table:
- `qualified_ref` = `_escape_name(ds_name) + "." + qualified_name`;
- `prefix` = outermost, `base_prefix` = innermost;
- `derivation` = `_PREFIX_TO_DERIVATION.get(base_prefix, "None")`;
- `number`;
- `explicit` = bool(prefixes).

`qualified_name` never holds the number.

## TESTS

`tests/test_field_lookup.py`:
- `Size [cm]` (stored `[Size [cm]]]`), given plain, as `[Size [cm]]]` and as
  `sum:Size [cm]:qk` → `[sum:Size [cm]]:qk]`.
- `[cm] Size [x]` as a caption keeps its outer brackets.
- `sum:Cost:qk`, where `[Cost]` is one field's internal name and another field's caption,
  → `[sum:Cost:qk]`; plain `Cost` → the field with that caption.
- A name with `:` and `.` (`Ratio: A.B`), plain and as `sum:Ratio: A.B:qk`.
- `pcto:sum:Amount:qk:2` → `prefix` `pcto`, `base_prefix` `sum`, derivation `Sum`,
  `qualified_name` `[pcto:sum:Amount:qk]`, `number` `:2`.
- Object-id column (`datatype='table'`), by internal name and as
  `[__tableau_internal_object_id__].[cnt:demo.csv_X:qk]`. Both give `qualified_name`
  `[__tableau_internal_object_id__].[cnt:demo.csv_X:qk]`; the default prefix is `cnt`.
- An exact field name that looks like a qualifier (a caption `a:b:c`) wins over the
  reading.
- `foo:Amount:qk` is found with prefix `foo` (the refusal comes in step 3).
- `_field_info` with explicit prefixes and with defaults.
- `_ref_datasource`: its existing tests keep passing from the new location.

Existing tests (`tests/test_xml_helpers.py`, `tests/test_worksheet_xml.py`,
`tests/test_formula_fields.py`, the tool tests) keep passing. A test that asserts the old
broken object-id reference `[sum:__tableau_internal_object_id__].[…:qk]` is changed to
the new form.

Slow or integration tests: none.
