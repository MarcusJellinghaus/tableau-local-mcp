# Step 4 — `tableau_set_tooltip` uses the field's aggregated reference on Tooltip

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_4.md`) only.
Steps 1–3 are done. Write the tests first, then the code. One commit: tests,
implementation, checks passing.

## WHERE

- `src/tableau_local_mcp/tooltip_refs.py` — one function
- `src/tableau_local_mcp/tools/tooltips.py` — `_resolve_field_ref`, `_build_tooltip_xml`,
  `tableau_set_tooltip`
- `docs/architecture/architecture.md` — extend the `tooltip_refs.py` bullet
- Tests: `tests/tools/test_tooltip_placeholders.py` (new; keeps
  `tests/tools/test_tooltip_dimensions.py` under the 600-line limit)

## WHAT

```python
def _tooltip_placeholder(table: etree._Element, info: dict[str, Any]) -> str | None
    # the reference a placeholder of this field uses, or None to keep the resolved one
```

`_resolve_field_ref(simple_name, root, own, notes, table)` and
`_build_tooltip_xml(tooltip_lines, root, own, notes, table)` get the sheet's `<table>`;
`tableau_set_tooltip` passes it.

## HOW

In both branches of `_resolve_field_ref` where `info` was found (not the Parameters
branch), after `_check_sheet_fields`: `chosen = _tooltip_placeholder(table, info)`; when it
is not None, return `f"<{chosen}>"`. Skip the choice when `info["number"]` is set (keep
today's form). Measures, date parts, sets, groups and a typed `attr:` stay as today
because `_tooltip_placeholder` returns None for them.

## ALGORITHM

```
if not _is_dimension(info) or info.prefixes != ("none",): return None
if _on_other_shelf(table, info.qualified_ref): return None
tips = list(dict.fromkeys(e.get("column") for e in table.iterfind("panes/pane/encodings/tooltip")))
forms = lambda p: {ds_part + _escape_name(f"{p}:{name}:{s}") for s in ("nk", "ok", "qk")}
attrs = [t for t in tips if t in forms("attr")]
if attrs: return attrs[0]
others = [t for t in tips if t in forms("usr") | forms("min") | forms("max")]
return others[0] if len(others) == 1 else None
```

The field's references on Tooltip are found by field name, whatever suffix they
have: a typed `none:Order Date:qk` resolves to `attr:Order Date:ok` when that is on
Tooltip. `ds_part`, `name` and the three suffix forms are the same as in `_none_refs`
(step 3); share a small private helper there, e.g.
`_forms(info, prefix) -> list[str]`, which `_none_refs` calls with `"none"`.

## DATA

`str | None`; the tooltip run text, e.g. `<[federated.sales].[attr:Region:nk]>`.

## TESTS

`tests/tools/test_tooltip_placeholders.py` (new; `BASE_TWB` from
`schema_cases.schema_case`, fixtures `write_twb`, `run_tool`; assert the exact run text):
- Region added to Tooltip first (`attr:`), then `tableau_set_tooltip` with `<Region>` →
  run `<[federated.sales].[attr:Region:nk]>`; same with typed `<none:Region:nk>` and
  `<[federated.sales].[none:Region:nk]>`.
- Region on Rows (Sheet 1) and on Tooltip as `attr:` → `<Region>` stays `none:`.
- Only `min:Region:nk` on Tooltip → `min:` used; `min:` and `max:` both there, no `attr:` →
  `none:` as today.
- Nothing on Tooltip → `none:` as today.
- Order Date added to Tooltip (`attr:Order Date:ok`) on a sheet where it is on no other
  shelf, then typed `<none:Order Date:qk>` → run `<[federated.sales].[attr:Order Date:ok]>`.
- `<Amount>` and a date part stay as today; typed `<attr:Region:nk>` stays as today.

Slow / integration tests: none.
