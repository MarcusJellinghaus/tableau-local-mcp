# Summary — #243: a dimension on Tooltip empties the whole chart

## Problem

`tableau_add_encoding(encoding_type="tooltip")` writes a dimension as `[ds].[none:X:nk]`.
Tableau shows that pill in red and draws nothing. The form Tableau accepts is `ATTR`:

```xml
<column-instance column='[Currency]' derivation='Attribute' name='[attr:Currency:nk]' pivot='key' type='nominal'/>
<tooltip column='[ds].[attr:Currency:nk]'/>
```

The issue (#243) holds all decisions; this plan implements them with the simplest design
reviewed in the discussion.

## Design (KISS)

One trigger, one helper module, no change to the shared prefix table.

- **Reference on Tooltip** (`tableau_add_encoding`): a dimension whose reference would be
  `none:` (default or typed) becomes
  - `usr:` for an aggregated calculated dimension (always, whatever `aggregation` says, no note);
  - `min:` / `max:` when `aggregation` is `min` / `max` (field's own suffix);
  - `attr:` otherwise, `derivation='Attribute'`, type unchanged; a note says it was written
    as `ATTR` and that `ATTR` shows `*` for several values; any other `aggregation` value
    adds a note that it was replaced by `ATTR`.
  - Aggregation switched off in the sheet (`<aggregation value='false'|'0'/>`) → as today.
  - Typed `attr:` in `field_name`: accepted on Tooltip only (also when aggregation is off),
    written as typed with derivation `Attribute`.
- **One repair trigger**: whenever the written reference of a dimension (not a group or
  set, role not measure) has base prefix `attr`, `usr`, `min` or `max`, the tool
  1. removes the field's `none:` references (`:nk`, `:ok`, `:qk`, compared exactly) from
     Tooltip in every pane,
  2. rewrites each such exact placeholder `<[ds].[none:X:..]>` in the sheet's custom tooltip
     text to the new reference, unless that exact reference is on another shelf (Rows,
     Columns, Pages, any encoding except Tooltip, all panes; filters don't count); runs that
     start with `<Sheet` are skipped,
  3. adds the new reference to the first pane when it isn't there ("already there" is
     looked up in the first pane only, as today).
  Reply: "Replaced" when 1 or 2 changed something, "Added" when only 3 did, "No change"
  when nothing changed. Unused column instances stay.
- **`tableau_set_tooltip`**: for a placeholder that resolves to a dimension's `none:`
  reference (default or typed): keep it when it is on another shelf; else use the field's
  `attr:` on Tooltip; else its only `usr:`/`min:`/`max:` there; else as today.
- **`ATTR` derivation set in one place**: `_PREFIX_TO_DERIVATION` stays unchanged (it is
  `_check_prefix`'s allowed list). `tooltip_refs._attr_info` sets `derivation='Attribute'`.
  `_resolve_sheet_field` gets an optional `extra_prefixes` argument; only the Tooltip call
  passes `("attr",)`.
- **Check**: new finding kind `tooltip-dimension` — a Tooltip encoding whose column
  instance has derivation `None` and whose field (the sheet's dependency copy) has role
  dimension and is not a group; sheets with aggregation switched off are skipped. Hint:
  `tableau_add_encoding with encoding_type='tooltip' on the same field`.
- **Describe**: `_instance_label` shows `ATTR(X)`, not `ATTRIBUTE(X)`.

## Architectural changes

- New core module `src/tableau_local_mcp/tooltip_refs.py`, shared by `tools/encodings.py`
  and `tools/tooltips.py` (tool modules can't import each other; `encodings.py`,
  `field_lookup.py` and `worksheet_xml.py` are near the 600-line limit). It imports
  `field_lookup` and `formula_text` only. Layer in `.importlinter`: the row of
  `worksheet_xml` (above `field_refs` and `field_lookup`).
- `checks/references.py` gets `tooltip_findings`, registered in `checks/run.py`; `checks/`
  still imports nothing else from the package (the aggregation-off test is repeated there).
- `field_refs._resolve_sheet_field` gets the keyword `extra_prefixes`.
- `field_reading._instance_label` maps the derivation `Attribute` to the label `ATTR`.

## Files

Created:
- `src/tableau_local_mcp/tooltip_refs.py`
- `tests/tools/test_tooltip_dimensions.py`
- `tests/tools/test_tooltip_placeholders.py`
- `tests/checks/test_tooltip_check.py`

Modified:
- `src/tableau_local_mcp/field_reading.py` — `ATTR` label
- `src/tableau_local_mcp/field_refs.py` — `extra_prefixes`
- `src/tableau_local_mcp/tools/encodings.py` — Tooltip reference and repair
- `src/tableau_local_mcp/tools/tooltips.py` — placeholder choice
- `src/tableau_local_mcp/checks/references.py`, `src/tableau_local_mcp/checks/run.py`,
  `src/tableau_local_mcp/checks/report.py` — new check and hint
- `.importlinter` — layer of `tooltip_refs`
- `docs/architecture/architecture.md` — new module, check, import rule
- `tests/test_worksheet_view.py` — `ATTR(X)` label
- `tests/checks/test_check_hints.py` — hint test
- `tests/schema_cases/cases_marks.py`, `tests/schema_cases/reply_cases_marks.py` — cases
- `tests/description_snapshot.json`, `tests/reply_snapshot.json` — regenerated
- `tests/LLM_TEST_PLAN.md` — hover case

## Steps

1. Describe shows `ATTR(X)`.
2. `tableau_add_encoding` writes a dimension on Tooltip as `ATTR` / `usr` / `min` / `max`.
3. `tableau_add_encoding` replaces the field's `none:` on Tooltip and in the custom text.
4. `tableau_set_tooltip` uses the field's aggregated reference on Tooltip.
5. `tableau_check_workbook` reports a dimension on Tooltip without aggregation; LLM test
   plan case.
