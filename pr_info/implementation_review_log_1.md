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
