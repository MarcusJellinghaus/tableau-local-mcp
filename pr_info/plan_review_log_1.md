# review-plan review log 1

## Round 1 — 2026-12-30

**Findings**:

I've finished checking the plan against the code. The structured report follows.

pr_info/steps/step_3.md:34 — medium — `field = _color_field(table)` with no condition removes today's `if wants_palette` gate. The "if field is not None" palette branch would then run on every coloured sheet, so a call with only `mark_color` would rewrite that sheet's palette entry. The plan should say that the existing palette branch keeps its `wants_palette` condition and that only the new path reads the field unconditionally.
pr_info/steps/step_3.md:38 — medium — Today's check "Give either palette_name or several custom_colors, not both." runs before the workbook is read, for `len(custom) > 1`. Unless that check moves after `shown` is known, the new refusal text never shows for two or more colours, and the planned test "`palette_name` with `custom_colors` → refused" can't pin the new message. The plan should say to move that check or to make it apply only on the old path.
pr_info/steps/step_3.md:35 — low — `_shown_measures(view, filt, label)` requires a non-None `filt` (step_1.md:16–17), but the text says the call "is None without a filter". The caller must call `_measure_names_filter(view)` first and skip the call when it returns None; the plan should say so.
pr_info/steps/step_2.md:30 — low — The draft `measure_filter` description is about 10 characters longer than today's text, which breaks the plan's own "not longer than today's" rule and the issue's "shorten" constraint for `TOOL_LIST_LIMIT`.
pr_info/steps/step_3.md:46 — low — Step 3 adds description text that counts against `TOOL_LIST_LIMIT` but has no fallback for a failing size test, unlike step_2.md:36.
pr_info/steps/step_2.md:69 — low — "add a column … to the test workbook" doesn't say whether this means the shared `BASE_TWB` or a copy local to the test. Changing `BASE_TWB` could change the output of other tests and snapshots that use it.

**Decisions**:

tasks

- In pr_info/steps/step_3.md (around line 34), state that the existing palette branch keeps its `if wants_palette` condition, and that only the new Measure Names colour path calls `_color_field(table)` unconditionally. A call with only `mark_color` must not rewrite the sheet's palette entry.
- In pr_info/steps/step_3.md (around line 38), say how the early check "Give either palette_name or several custom_colors, not both." (run before the workbook is read, for `len(custom) > 1`) is handled. Either move it after `shown` is known or limit it to the old path, so the new refusal message is reachable and the planned test "`palette_name` with `custom_colors` → refused" pins the new text.
- In pr_info/steps/step_3.md (around line 35), say that the caller first calls `_measure_names_filter(view)` and skips `_shown_measures(view, filt, label)` when that returns None, since `_shown_measures` needs a non-None `filt` (step_1.md:16–17). Remove the wording that the call 'is None without a filter'.
- In pr_info/steps/step_2.md (around line 30), shorten the draft `measure_filter` description so it is no longer than today's text, to meet the plan's own rule and the issue's TOOL_LIST_LIMIT 'shorten' constraint.
- In pr_info/steps/step_2.md (around line 69), say that the new column goes into a copy of the test workbook local to the new test, not the shared `BASE_TWB`, so other tests and snapshots stay unchanged.

**Changes**:

applied
applied
applied
applied
applied
applied

## Round 2 — 2026-12-30

**Findings**:

pr_info/steps/step_3.md:38 — medium — The plan doesn't say that the new per-measure path replaces the existing `if field is not None` palette branch. With two or more `custom_colors`, `wants_palette` is True, so `field` is set (line 34 keeps that condition) and the old branch would still run: `_palette_encoding` drops the new maps, writes `<preferences>` and sets `reverse=`. State that when `shown` is not None the old palette branch is skipped, and that only `_measure_colors` and the mark colour from `params.mark_color` apply.

**Decisions**:

tasks

- In pr_info/steps/step_3.md (around line 38), say that when `shown` is not None the new per-measure path replaces the existing `if field is not None` palette branch: skip that branch (no `_palette_encoding`, no `<preferences>` write, no `reverse=`), and apply only `_measure_colors` and the mark colour from `params.mark_color`.

**Changes**:

applied
applied

## Round 3 — 2026-12-30

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
