# review-plan review log 1

## Round 1 — 2027-01-01

**Findings**:

pr_info/steps/step_3.md:26 — medium — `tools/filters_worksheet.py` (576 lines) gains the shared input, refusals and per-sheet reply here and the join path in step 4, so it is likely to pass 600, and unlike step 2 neither step says where the excess goes. Have the shared checks, placement and reply sentences live in `filter_sharing.py` and require the tool module to stay ≤600.
pr_info/steps/step_4.md:26 — medium — Placing a copied template through `_share_filter(..., info, ...)` uses the `info` resolved from the input, whose `column` can differ from the template's (suffix, or a legacy ref matched by `legacy_ref`). The sheets would then get dependencies and card cleanup for another column instance. Resolve `info` from the template's `column`, or refuse a mismatch.
pr_info/steps/step_2.md:49 — low — An explicit `aggregation` other than `none` on an already aggregated calculated field is not refused, so the kind check would pass `sum` on it for a number parameter.
pr_info/steps/step_2.md:38 — low — The fallback module `action_fields.py` has no `.importlinter` layer or `architecture.md` entry named, and the layers contract is exhaustive.
pr_info/steps/step_3.md:43 — low — With any-case matching, `unique(...)` and `_sharing_note` must use the resolved worksheets and their real names. Otherwise `A` plus `a` counts as two sheets, and the note can name the edited sheet.
pr_info/steps/step_4.md:18 — low — `mode='exclude'` without `values` would join and silently ignore the mode. It should be refused as an unused input.

**Decisions**:

tasks

- In pr_info/steps/step_3.md (and step_4.md where the join path is added), state that the shared checks, placement and reply sentences live in `filter_sharing.py`, and require `tools/filters_worksheet.py` to stay at or under 600 lines.
- In pr_info/steps/step_4.md, require that placing a copied template resolves `info` from the template's `column`, not from the input's resolved `info` (or refuses a mismatch), so each target sheet gets dependencies and card cleanup for the same column instance as the template. Add a test for a template whose column differs from the input's, e.g. by suffix or a legacy ref.
- In pr_info/steps/step_2.md, require refusing an explicit `aggregation` other than `none` on an already aggregated calculated field, before the parameter kind check, and add a test for it.
- In pr_info/steps/step_3.md, require that `unique(...)` and `_sharing_note` use the resolved worksheets and their real names, so that `A` plus `a` counts as one sheet and the note never names the edited sheet. Add a test for this.
- In pr_info/steps/step_4.md, require that `mode='exclude'` without `values` is refused as an unused input instead of joining and silently ignoring the mode, and add a test for it.

**Changes**:

applied
applied
applied
applied
applied
applied

## Round 2 — 2027-01-01

**Findings**:

`pr_info/steps/step_1.md:26` — medium — No step asks to update the client-facing text of `add_action`: its docstring ("filter, highlight, or URL"; "Every source and target must be a worksheet on the dashboard", which is false for a go-to-sheet target) and the `action_type` field description would stay stale after steps 1 and 2, leaving an LLM unaware of the new types. Require updating both in step 1 and in step 2.
`pr_info/steps/step_2.md:38` — low — The fallback module `action_fields.py` has no `.importlinter` layer or `docs/architecture/architecture.md` entry named, although the layers contract is exhaustive.

**Decisions**:

tasks

- In pr_info/steps/step_1.md and pr_info/steps/step_2.md, require updating the client-facing text of `add_action` for the new action type each step adds: the docstring (the list of action types, and the rule that every source and target must be a worksheet on the dashboard, which is false for a go-to-sheet target) and the `action_type` field description.

**Changes**:

applied
applied

## Round 3 — 2027-01-01

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
