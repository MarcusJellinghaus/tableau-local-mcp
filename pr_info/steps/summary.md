# Summary — #106: fields given with their datasource (`[ds].[sum:Amount:qk]`)

## Goal

`tableau_analyze_visuals` and the workbook file show shelves in the long form
`[federated.a].[sum:Amount:qk]`. Tools that get this text back as a field must:

- write the same reference as for `sum:Amount:qk` when the datasource is the right one;
- raise an error naming the datasource when it is unknown or not allowed, and write nothing;
- remove only the filters and sorts of the datasource the input names;
- handle names with `]`, `:` and `.` (`Size [cm]` is stored `[Size [cm]]]`).

The issue (#106) is the full specification: covered tools, allowed datasources per tool,
name and prefix rules, error texts, tests. This plan doesn't repeat it, so read the issue
together with each step.

## Design (KISS)

The work splits into three parts: **parse text**, **split off the datasource**, **look up
in one datasource**. Each caller adds its own one-line rule on which datasource it allows.

1. **Text parser** (`formula_text.py`, text only):
   - `_split_chain(text)`: `[a].[b].[c]` → `("[a]", "[b].[c]")`; `None` for fewer than
     two names. It uses `_is_name_chain` first, so `[ds].[Size [cm]]]` works.
   - `_qualifier_readings(text)`: the readings of `prefix:name:suffix`, in this order:
     - a one-name chain loses its brackets first (`[sum:Amount:qk]` reads like
       `sum:Amount:qk`), then a trailing `:<digits>` is cut;
     - first reading: one prefix, and the name is everything between the first and the
       last colon;
     - then one reading per leading table-calc prefix dropped
       (`pcto:sum:Amount:qk` → `(pcto,)`/`sum:Amount`, then `(pcto, sum)`/`Amount`);
     - for a chain of two or more names, the qualifier sits in the last name (object-id
       column).
2. **Lookup in one datasource** (`xml_helpers.py`):
   - `_resolve_field_full` keeps its signature and still never raises. That matters
     because the tooltip and `set_xml._member_datatype` call it.
   - The order of attempts:
     1. as a plain field: the caption pass over the text as given and without one pair of
        brackets (only when it is exactly one bracketed name), then the internal-name pass
        over both, so `[Cost]` finds the same field as `Cost`;
     2. then its qualifier readings in reading order, each internal name before caption.
   - No `strip("[]")`.
   - The end of the function becomes `_field_info(column, ds_name, prefixes, suffix)`,
     which builds the reference from a column. Encoding with `aggregation`, sort and the
     relative date filter call it directly instead of rebuilding a text.
   - Object-id column: the qualifier goes into the last part, with default `cnt` for
     `datatype='table'`.
   - `_ref_datasource` moves here from `formula_fields.py`, as the issue demands, and
     `_ds_label` with it, so `field_refs` can name a datasource without copying it.
3. **New module `field_refs.py`** (input references; own import layer between
   `xml_helpers` and `dashboard_xml`/`formula_fields`). It holds:
   - `_split_field_input(root, text, ds)` → `(named datasource | None, field part)`. It
     tries the whole text as a field of `ds` first, then reads the first name as a
     datasource (`_ref_datasource`: unknown → `Unknown datasource [nope] in …`).
   - `_resolve_any_field` (split + lookup in the named datasource) for reorder and set
     axis, which allow every datasource.
   - `_resolve_sheet_field` (own datasource only, prefix check) for the seven
     single-datasource tools. Another datasource, `[Parameters]` included, gives
     `X belongs to 'Plan', not 'Sales'.`, plus ` Set datasource_name.` where the tool has
     that parameter.
   - `_check_prefix(field, prefix)`, moved from `worksheets_modify.py`. The stored
     `prefix` is the outermost one, so table-calc forms (`pcto:…`) are refused everywhere
     without a flag; only reorder checks the inner `base_prefix`.
   - `_field_matcher(root, own_ds, field_name, *, own_only=False)`, which replaces
     `xml_helpers._ref_matches_field` for the removal tools and the dashboard filter. It
     reads the input once, so an unknown datasource raises before anything is removed. A
     plain name is looked up in the datasource of each stored reference. A
     `prefix:name:suffix` without a datasource matches only `own_ds`.
4. **No special cases** for `[:Measure Names]` and `[Multiple Values]`. They aren't
   fields, so they fail with the normal "not found" error, which is the error the issue
   calls clear for reorder.
5. **Tooltip**:
   - plain `<Amount>` searches the sheet's own datasource first;
   - the long form checks its datasource and checks the field with
     `formula_fields._known_fields`/`_match`, without a prefix check;
   - the datasource is written by its internal name.

### `_resolve_field_full` info dict (keys added: `base_prefix`, `number`, `explicit`)

| key | meaning |
|---|---|
| `qualified_ref` | `[ds].[pfx:name:sfx]` (object-id: `[ds].[a].[pfx:b:sfx]`) |
| `qualified_name` | the part after the datasource; also the `column-instance` name |
| `column_elem` | the field's column (a new detached one for a raw connection column) |
| `internal_name` | `_unbracket` of the column name |
| `prefixes` | all prefixes, outermost first, e.g. `("pcto", "sum")` |
| `prefix` | outermost prefix, e.g. `pcto` |
| `base_prefix` | innermost prefix, the one the derivation comes from, e.g. `sum` |
| `suffix`, `derivation`, `ci_type` | as today |
| `number` | `":2"` when the input ended in a number, else `""`; only reorder writes it |
| `explicit` | True when prefix and suffix came from the input |

### Import layers (`.importlinter`)

```
workbook_io | dashboard_xml | … | formula_fields
field_refs                                  <- new layer
app | state | xml_helpers | …
formula_text
```

## Files

Created:
- `src/tableau_local_mcp/field_refs.py`
- `tests/two_datasources.py` (shared workbook XML: `Sales` = `federated.a`, `Plan` = `federated.b`)
- `tests/test_formula_qualifiers.py`
- `tests/test_field_lookup.py`
- `tests/test_field_refs.py`
- `tests/tools/test_field_refs_writing.py`
- `tests/tools/test_field_refs_shelves.py`
- `tests/tools/test_field_refs_removing.py`
- `tests/tools/test_field_refs_tooltip.py`

Modified:
- `src/tableau_local_mcp/formula_text.py`
- `src/tableau_local_mcp/xml_helpers.py`
- `src/tableau_local_mcp/formula_fields.py` (imports `_ref_datasource`)
- `src/tableau_local_mcp/dashboard_xml.py`
- `src/tableau_local_mcp/tools/worksheets_create.py`
- `src/tableau_local_mcp/tools/worksheets_combo.py`
- `src/tableau_local_mcp/tools/worksheets_modify.py`
- `src/tableau_local_mcp/tools/filters_worksheet.py` (must stay ≤ 600 lines)
- `src/tableau_local_mcp/tools/filters_datasource.py`
- `src/tableau_local_mcp/tools/annotations.py`
- `src/tableau_local_mcp/tools/encodings.py`
- `src/tableau_local_mcp/tools/actions.py`
- `src/tableau_local_mcp/tools/formatting.py`
- `src/tableau_local_mcp/tools/sorts.py`
- `src/tableau_local_mcp/tools/tooltips.py`
- `.importlinter`
- `docs/architecture/architecture.md`
- `tests/test_xml_helpers.py` (the `_ref_matches_field` tests move to the new matcher)
- `vulture_whitelist.py` only if a new name needs it

Not changed: tool descriptions and the tool list (`tests/tool_snapshot.json`), success
replies, `_find_column_in_ds`.

## Steps

1. Text parser: `_split_chain`, `_qualifier_readings`.
2. Lookup: `_field_info`, new `_resolve_field_full`, `_ref_datasource` moved.
3. `field_refs.py`: split, own-datasource check, prefix check; new import layer.
4. Single-datasource writing tools: create, combo, worksheet filter, reference line,
   encoding, modify.
5. Action: one datasource per side, `field-captions` from the field's caption.
6. Reorder and set axis: every datasource of the workbook.
7. Sort and relative date filter: build from the column (`Size [cm]`).
8. Removal matcher: remove worksheet filter, remove sort, remove datasource filter,
   dashboard filter.
9. Tooltip.
