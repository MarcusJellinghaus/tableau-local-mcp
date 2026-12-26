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

## Round 2 — 2026-12-26

**Findings**:

`pr_info/steps/step_2.md:44` — medium — The "neither given" check runs before the font check. So a call with only font options (no `title_text`, no `hide_title`) gets "Give title_text, hide_title or both." The issue wants font options without text to get an error that says they need `title_text`, whether or not `hide_title` is set. Run the font check first, or include that case in it, and add the case (font option only, no `title_text`, no `hide_title`) to the font-options test list at line 77.

**Decisions**:

tasks

- In pr_info/steps/step_2.md (around line 44), move the font-options check ahead of the 'neither given' check. A call with font options but no `title_text` must get the error saying font options need `title_text`, whether or not `hide_title` is set. It must not get 'Give title_text, hide_title or both.'
- In the font-options test list in pr_info/steps/step_2.md (around line 77), add a case with a font option only (no `title_text`, no `hide_title`). It must expect the error saying font options need `title_text`.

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
