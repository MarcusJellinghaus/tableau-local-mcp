# review-plan review log 1

## Round 1 — 2026-12-26

**Findings**:

`pr_info/steps/step_1.md:49` — medium — A sheet window with no `<cards>` element counts as "hidden" under this rule. `_show_title` can't add a title card to such a window, so `hide_title=False` never takes effect and later placements still hide the title. Treat a title as hidden only when the window has `<cards>` and no title card, which is the state `_show_title` can undo. Add a test for a window without `<cards>`.

**Decisions**:

tasks

- In pr_info/steps/step_1.md (around line 49), change the hidden-title rule: a sheet title counts as hidden only when its window has a `<cards>` element and no title card in it. That is the only state `_show_title` can undo. A window with no `<cards>` element must not count as hidden, so `hide_title=False` is never silently ignored and later placements do not keep hiding the title.
- Add a test to the step 1 plan's test list: a sheet window that has no `<cards>` element is not treated as having a hidden title, and placing the sheet with `hide_title=False` and then placing it again does not hide the title.

**Changes**:

applied
applied
applied
