# review-plan review log 1

## Round 1 — 2026-12-26

**Findings**:

pr_info/steps/step_3.md:59 — medium — `_remove_filter_box` gets the window through `_worksheet_window`, which creates a missing window, and that new window is visible. So removing any filter (include/exclude/range, not just `all`), or a relative-date filter replacing an `:ok` filter, now adds a window and a tab to a sheet that had none. Issue Decision 9 allows creating the window only on the add path. The removal path should only look the window up (class + name) and skip the card cleanup when there is none.

pr_info/steps/step_3.md:101 — medium — The plan relies on existing tests passing even though removal now creates windows, instead of testing the side effect. Add a TESTS item: removing a non-`all` filter from a sheet without a window leaves the workbook without a new window.

pr_info/steps/step_2.md:55 — medium — The pseudocode `win.find("cards") or new <cards>` (and `view.find("slices") or new <slices>` at line 57) breaks if copied literally: an lxml element with no children is falsy, so an existing empty `<cards/>` would get a duplicate. The ALGORITHM should say `is None` checks explicitly.

pr_info/steps/summary.md:92 — low — The summary says the architecture doc's `worksheet_xml.py` entry lists the filter box helpers. Only step 1 edits that doc (step_1.md:19, cards and same-field filters), and steps 2 and 3 add `_show_filter_box`/`_remove_filter_box` without updating it.

**Decisions**:

tasks

- In pr_info/steps/step_3.md (around line 59), change `_remove_filter_box` so it only looks up the existing window by class and name and never creates one. Use a lookup that does not create, not `_worksheet_window`. If no window exists, skip the card cleanup. State that creating a window is allowed only on the add path (issue Decision 9). This covers removing include/exclude/range filters and a relative-date filter replacing an `:ok` filter.
- In pr_info/steps/step_3.md TESTS (around line 101), add a test: removing a non-`all` filter from a sheet that has no window leaves the workbook without a new window or tab.
- In pr_info/steps/step_2.md ALGORITHM (lines 55 and 57), replace `win.find("cards") or new <cards>` and `view.find("slices") or new <slices>` with explicit `is None` checks. An lxml element with no children is falsy, so `or` would add a duplicate next to an existing empty `<cards/>` or `<slices/>`.
- Make pr_info/steps/summary.md (around line 92) match the steps. Either add the `_show_filter_box`/`_remove_filter_box` helpers to the architecture doc's `worksheet_xml.py` entry in step 2 or step 3, or remove that claim from the summary.

**Changes**:

applied
applied
applied
applied
applied
