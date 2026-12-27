# review-plan review log 1

## Round 1 — 2026-12-27

**Findings**:

pr_info/steps/step_2.md:80 — medium — `test_without_dashboard_background_title_is_untouched` checks only that no `dash-title` rule is written on a dashboard that has none. It does not test the issue's actual decision, "Without `dashboard_background_color` the title is not touched", because no title colour exists beforehand. Fix: make a first call with `dashboard_background_color` and `text_color='#ffffff'`, then a second call with `dashboard_name`, `background_color` and `text_color='#000000'`, and assert `_title_rule` still holds the exact `#ffffff` XML.
pr_info/steps/step_2.md:68 — low — `_title_rule(dash)` takes a dashboard element, but each `_apply` stores a new deep copy of the tree. A `dash` obtained before the call is stale. State that tests pass `_find_dashboard(workbook, "Dash")` after each apply, as the existing tests do.

**Decisions**:

tasks

- In pr_info/steps/step_2.md (around line 80), rewrite `test_without_dashboard_background_title_is_untouched` so it tests the issue's decision that the title is left alone without `dashboard_background_color`. First call: pass `dashboard_background_color` and `text_color='#ffffff'`. Second call: pass `dashboard_name`, `background_color` and `text_color='#000000'`, with no `dashboard_background_color`. Then assert that `_title_rule` still holds exactly the XML written by the first call (`#ffffff`).
- In pr_info/steps/step_2.md (around line 68), state that every `_apply` stores a fresh deep copy of the tree, so tests must pass `_find_dashboard(workbook, "Dash")`, looked up again after each apply, to `_title_rule`. The existing tests already do this. Tests must never reuse a `dash` element fetched before the call.

**Changes**:

applied
applied
applied
