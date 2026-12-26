# review-implementation review log 1

## Round 1 — 2026-12-26

**Findings**:

`src/tableau_local_mcp/tools/tooltips.py:131` — medium — A tooltip reference given with its datasource and a prefix keeps the field part exactly as typed. If the field is named by its caption, e.g. `<[federated.a].[sum:Cost:qk]>` where "Cost" is the caption of `[Calculation_9]`, the tooltip gets `[federated.a].[sum:Cost:qk]`, which is a broken reference. The short form `<sum:Cost:qk>` correctly writes `[federated.a].[sum:Calculation_9:qk]`, so this breaks the issue's rule that the long form gives the same result as the short form. Fix: when `info` is found, write it from `info` (internal name, keeping the given prefixes and number) and keep the typed text only when `info` is None (sets, `<local-name>` fields, Parameters). Found by reading the code, not run. No test covers it: `tests/tools/test_field_refs_tooltip.py:71` has no long-form case where a caption and an internal name differ.

**Decisions**:

tasks

- In src/tableau_local_mcp/tools/tooltips.py around line 131, when a tooltip reference is given with its datasource and a prefix (e.g. `<[federated.a].[sum:Cost:qk]>`) and the field lookup returns `info`, build the written reference from `info`'s internal name, keeping the given derivation/type prefixes and any number. The result must be `[federated.a].[sum:Calculation_9:qk]`, the same as the short form `<sum:Cost:qk>` produces. Keep the field part exactly as typed only when `info` is None (sets, `<local-name>` fields, Parameters).
- Add a test in tests/tools/test_field_refs_tooltip.py for a long-form tooltip reference with a datasource and a prefix whose field is named by a caption that differs from its internal name (e.g. caption `Cost` for `[Calculation_9]`). Assert that it writes the same reference as the matching short form.

**Changes**:

applied
applied
applied

## Round 2 — 2026-12-26

**Findings**:

`src/tableau_local_mcp/tools/sorts.py:114` — medium — `tableau_add_sort` now builds the sort reference from the `_find_column_in_ds` result. That function returns the first column whose caption or internal name matches, in column order. The old code used `_resolve_field_full`, which checks captions first, as the shelves do (#97). Case: field A has internal name `[Cost]`, and field B `[Calculation_9]` has the caption "Cost". The shelves write B for `Cost`, but the sort is written on A if A comes first. That breaks the "as the shelves write it" promise in the comment at lines 112-113. Fix: keep `_find_column_in_ds` as the gate that refuses the long form, but take the field from `_resolve_field_full(params.field_name, ds, ds_name)`, which no longer uses `strip("[]")`. No test covers a sort in this case. Found by reading the code, not run.

**Decisions**:

tasks

- In src/tableau_local_mcp/tools/sorts.py around line 114, keep `_find_column_in_ds` as the gate that refuses an unknown long-form field. Build the sort reference from `_resolve_field_full(params.field_name, ds, ds_name)` so captions are checked first, the way the shelves resolve them. Example: one field has internal name `[Cost]` and another, `[Calculation_9]`, has the caption "Cost"; `Cost` must resolve to `[Calculation_9]` whatever the column order.
- Add a test for `tableau_add_sort` in that case. The datasource has a field with internal name `[Cost]` listed before a field `[Calculation_9]` whose caption is "Cost". Assert that a sort on `Cost` references `[Calculation_9]`, the same field the shelves write.

**Changes**:

applied
applied
applied

## Round 3 — 2026-12-26

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
