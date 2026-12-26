# Step 8 — Removing filters and sorts, dashboard filter: match by the datasource the input names

## LLM prompt

> Read `pr_info/steps/summary.md`, issue #106 (the "Removing hits the wrong datasource"
> bullet, the rows "Removing and dashboard filters" and "`prefix:name:suffix` without a
> datasource") and this file. Implement step 8 only: tests first, then `_field_matcher`
> in `field_refs.py`, which replaces `xml_helpers._ref_matches_field` in all four
> callers; then the architecture doc. `tools/filters_worksheet.py` must not grow beyond
> 600 lines; if it would, write one line to `pr_info/.blocked.txt` and stop. One commit.

## WHERE

- `src/tableau_local_mcp/field_refs.py`: `_field_matcher`, `_stored_parts`
- `src/tableau_local_mcp/xml_helpers.py`: `_ref_matches_field` removed
- `src/tableau_local_mcp/tools/filters_worksheet.py`: `tableau_remove_worksheet_filter`
- `src/tableau_local_mcp/tools/sorts.py`: `tableau_remove_sort`
- `src/tableau_local_mcp/tools/filters_datasource.py`: `tableau_remove_datasource_filter` (`own_only=True`)
- `src/tableau_local_mcp/dashboard_xml.py`: `_quick_filter_param`
- `tests/test_xml_helpers.py`: the `_ref_matches_field` tests move to `tests/test_field_refs.py` with the new API
- `tests/tools/test_field_refs_removing.py` (new)
- `docs/architecture/architecture.md`: `xml_helpers` bullet (matcher gone), `field_refs` bullet

## WHAT

```python
def _stored_parts(root: etree._Element, own: etree._Element, column_ref: str) -> tuple[etree._Element, str]: ...
def _field_matcher(
    root: etree._Element, own: etree._Element, field_name: str, *, own_only: bool = False
) -> Callable[[str], bool]: ...
```

`own` is the sheet's datasource (`_find_ws_datasource`), or the datasource whose filters
are removed. A stored reference without a datasource part, such as a datasource filter's
`[Amount]`, belongs to `own`.

## ALGORITHM

```
_stored_parts: split = _split_chain(ref); if split and a top-level ds has name == _unbracket(split[0]): return ds, split[1]
               else return own, ref
_field_matcher:  named, part = _split_field_input(root, field_name, own)        # unknown ds raises here, once
    if own_only and named not in (None, own): raise ToolFailure(_other_ds_message(field_name, named, own, True))
    matches(ref): stored_ds, rest = _stored_parts(root, own, ref)
        if named is not None and stored_ds is not named: return False
        info = _resolve_field_full(part, stored_ds, "")
        if info and info["explicit"]: return (named is not None or stored_ds is own) and rest.lower() == info["qualified_name"].lower()
        wanted = info["column_elem"].get("name") if info else text fallback (as today: leading ":" ignored)
        return rest names wanted, or one of _qualifier_readings(rest) has the name wanted (any prefixes, any suffix)
```

- Comparisons ignore case, as today.
- Names are compared in bracketed form: a plain reading name goes through `_escape_name`
  first, so it compares with a column name such as `[Calculation_7]` or `[Size [cm]]]`.
  `rest` and `part` are one bracketed name such as `[sum:Size [cm]]:qk]`; step 1's
  `_qualifier_readings` takes those brackets off itself, so its reading name is the plain
  `Size [cm]` and `_resolve_field_full(part, …)` gets prefix `sum`, not `[sum`.
- For an explicit input with a number (`:qk:2`), the number is put back before the
  closing bracket of `qualified_name` before comparing.
- Stored names are read with `_chain_names` and `_unbracket`, never with `strip("[]")`.

## HOW

- Each tool builds the matcher once, before its loop:
  `matches = _field_matcher(root, ds, params.field_name)`.
- The loop calls `matches(elem.get(attr, ""))`.
- `_quick_filter_param(root, ws, field_name)` takes `own` from `_find_ws_datasource` and
  returns the first filter column that `matches`.
- An unknown datasource now raises before anything is removed. "No matching …" errors
  stay for inputs that match nothing.

## DATA

`Callable[[str], bool]`.

## TESTS

`tests/tools/test_field_refs_removing.py`: `Sheet 1` gets filters on `Amount` of both
datasources (`[federated.a].[sum:Amount:qk]`, `[federated.b].[sum:Amount:qk]`) and a sort.
- `tableau_remove_worksheet_filter`:
  - `[federated.b].[sum:Amount:qk]` removes only Plan's;
  - `sum:Amount:qk` removes only Sales's (the sheet's own);
  - plain `Amount` removes both;
  - `[Plan].[Target]` (a caption) removes the filter on `[federated.b].[usr:Calculation_7:qk]`;
  - `[nope].[Amount]` → `Unknown datasource [nope] in [nope].[Amount].`, nothing removed;
  - `Size [cm]` removes the filter stored as `[federated.a].[sum:Size [cm]]:qk]`.
- `tableau_remove_sort`: the same long-form, short-form and unknown-datasource cases on
  sorts.
- `tableau_remove_datasource_filter` on Sales:
  - `[Amount]` stored, given as `[federated.a].[Amount]` → removed;
  - `[federated.b].[Amount]` → `belongs to 'Plan', not 'Sales'. Set datasource_name.`,
    nothing removed;
  - `Size [cm]` stored as `[Size [cm]]]` → removed;
  - `[nope].[Amount]` → `Unknown datasource [nope] in [nope].[Amount].`, nothing removed.
- `tableau_add_dashboard_filter` for `Sheet 1` with filters on both datasources:
  - `[federated.a].[sum:Amount:qk]` (the sheet's own datasource) adds the card of Sales's
    filter, `[federated.a].[sum:Amount:qk]`;
  - `[federated.b].[sum:Amount:qk]` adds the card of Plan's filter;
  - `[nope].[Amount]` → `Unknown datasource [nope] in [nope].[Amount].`, nothing added.

`tests/test_field_refs.py`: the cases of the old `_ref_matches_field` tests (other name
with the same prefix, caption, any derivation, full form, several prefixes,
`[:Measure Names]`, unknown name, datasource filter form) with the new API.

The "unknown name" case changes its expectation. Today
`_ref_matches_field(_MATCH_DS, "[ds].[none:Foo:nk]", "Foo")` is True. With
`_stored_parts`, `[ds]` is no datasource of the workbook, so the whole reference stays
`rest` and belongs to `own`; its reading name is the chain `[ds].[Foo]`, not `[Foo]`, so
the matcher for `Foo` returns **False**. The moved test asserts False for that reference
and adds `[federated.a].[none:Foo:nk]` (a known datasource, `Foo` not a field of it),
which still matches `Foo` through the text fallback (True).

Existing tests in `tests/tools/test_filters_worksheet.py`, `tests/tools/test_sorts.py`,
`tests/tools/test_filters_datasource.py` and `tests/tools/test_dashboard_filter.py` keep
passing.

Slow or integration tests: none.
