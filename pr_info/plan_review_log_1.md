# review-plan review log 1

## Round 1 — 2026-12-26

**Findings**:

pr_info/steps/step_1.md:86 — high — The issue requires an error when `field_mappings` is passed to a URL action ("`field_mappings` for highlight or URL: error"). The plan rejects it only for highlight. The URL branch (line 96–97) checks only `target_worksheets` and `url`, so a URL action with mappings is still accepted and counted in the reply.
pr_info/steps/step_1.md:123 — high — The TESTS item has no case for `field_mappings` on a URL action, so this requirement has no failing-first test in any step.
pr_info/steps/step_7.md:53 — high — `_remove_sheet_refs` runs the "no source or no target sheet → remove" rule on every workbook action, not only on actions the removed sheet affected. Example: a `nav-action` whose `target` param names a dashboard with no worksheet zones (a landing page) gets `targets == []` and is deleted when any unrelated worksheet is removed. The issue says "when removing a worksheet *leaves* an action without…". Apply the rule only to actions that referenced the sheet, or whose sheet sets were non-empty before the removal and are empty after, and add a test that an unrelated action survives.
pr_info/steps/step_5.md:32 — medium — `_exclude_items` doesn't say where it reads `exclude`: `command/param` for `<action>`, `params/param` for `nav-action`, `edit-group-action` and `edit-parameter-action` (the XSD allows `exclude` in both). `_target_params` spells this out. Step 7 relies on `_exclude_items` to rename and drop `exclude` items "in all four action types", so leaving it unstated risks covering only `<action>`.
pr_info/steps/step_3.md:72 — medium — The "target sheets on different datasources" test only says to add a second datasource and a worksheet on it. That worksheet must also be placed on dashboard `Dash`. Otherwise the Step 1 "not on dashboard" check returns its error first and the test passes without exercising `_side_datasource`.
pr_info/steps/step_1.md:10 — medium — Step 1 does a lot in one commit: a new module, moving `_action_info`/`_COMMAND_TYPES`, `.importlinter` and architecture-doc changes, the shared fixture, a rewrite of the builder with all its checks, and about 14 tests. Consider splitting it into (a) the move plus `_ACTIONS_ORDER`, the `<actions>`/`<action>` placement and the error prefixes, and (b) the source/exclude/activation form and the dashboard-membership checks, so each commit stays reviewable.

**Decisions**:

tasks

- In pr_info/steps/step_1.md (around lines 86-97), make the URL action branch reject `field_mappings` with an error, the same way the highlight branch does, so a URL action with mappings is refused and not counted in the reply.
- In pr_info/steps/step_1.md TESTS (around line 123), add a failing-first test that passing `field_mappings` to a URL action returns the error.
- In pr_info/steps/step_7.md (around line 53), change `_remove_sheet_refs` so the 'no source or no target sheet -> remove' rule applies only to actions that referenced the removed sheet (their source or target set was non-empty before removal and is empty after). Add a test that an unrelated action, such as a nav-action targeting a dashboard with no worksheet zones, survives when an unrelated worksheet is removed.
- In pr_info/steps/step_5.md (around line 32), say where `_exclude_items` reads `exclude`: `command/param` for `<action>`, and `params/param` for `nav-action`, `edit-group-action` and `edit-parameter-action`. Say the same for the step 7 rename/drop of exclude items across all four action types.
- In pr_info/steps/step_3.md (around line 72), state that the test's second-datasource worksheet must also be placed on dashboard `Dash`, so the test reaches the `_side_datasource` check and not the 'not on dashboard' error.

**Changes**:

applied
applied
applied
applied
applied
applied

## Round 2 — 2026-12-26

**Findings**:

pr_info/steps/step_5.md:69 — medium — `_action_sheets` treats a `target` param that names a dashboard as that dashboard's worksheets for every action type. For a `nav-action` the dashboard itself is the target. Step 7 (`pr_info/steps/step_7.md:66`) then removes a `nav-action` whose target dashboard still exists when that dashboard's last worksheet is removed: the action is lost, and the reply counts it as cleaned up. Resolve a `nav-action` target param that names an existing dashboard to a non-empty value (or `None`), so only a missing target sheet or dashboard removes it. Add a Step 7 test: removing the only worksheet of dashboard `D2` keeps a `nav-action` from `Sheet 1` to `D2`.

**Decisions**:

tasks

- In pr_info/steps/step_5.md (around line 69), change `_action_sheets` so a `nav-action` whose `target` param names an existing dashboard counts that dashboard as its target, not the dashboard's worksheets. Its target set must stay non-empty, or the action must be skipped, while the dashboard exists, so only a missing target sheet or dashboard removes it. Update pr_info/steps/step_7.md (around line 66) to match. Add a Step 7 test: removing the only worksheet of dashboard `D2` keeps a `nav-action` from `Sheet 1` to `D2`, and the reply does not count that action as cleaned up.

**Changes**:

applied
applied

## Round 3 — 2026-12-26

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
