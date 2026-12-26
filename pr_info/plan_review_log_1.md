# review-plan review log 1

## Round 1 — 2026-12-26

**Findings**:

`pr_info/steps/step_1.md:40` — medium — `_check_dashboard_size` arrives in step 1 with no caller and no test ("Its test cases come with step 3"). vulture (60% confidence, no whitelist) reports it as unused, so step 1 doesn't leave the checks clean. Move the helper and its constant to step 3, where it gets its first caller and its tests.
`pr_info/steps/step_1.md:87` — medium — The issue says every tool that writes a zone adds the edge note, but the edge-note tests only cover `tableau_add_dashboard_object`. The `{notes}` insertion in `tableau_add_dashboard_filter` and `tableau_add_dashboard_container` is untested. Parametrize the right-edge and bottom-edge cases over `ZONE_TOOLS`.
`pr_info/steps/step_3.md:49` — low — The issue asks for one case per tool with 0 as width. The plan has `height=0` and `max_height=0` but no `width=0` (fixed) or `min_width`/`max_width=0` (range).
`pr_info/steps/step_5.md:48` — low — There is no 0-as-width case: `new_height=0` is tested, but neither `new_width=0` nor `add_ws_w=0`.
`pr_info/steps/step_2.md:54` — low — The "Only `y`" case gives no value. The fixture's worksheet zone is at `y=6000, h=94000`, so only `y > 6000` reaches over the edge. Name the value, e.g. `y=10000` → `bottom edge (y + h = 104000 > 100000)`.
`pr_info/steps/step_4.md:31` — low — Only step 4 checks the size limit, but steps 5 and 7 also grow `dashboards.py` (552 lines today). A stop-and-block rule isn't a plan. Instead, move the two function-local `import uuid` statements in `tableau_create_dashboard` to module level (a small cleanup that saves lines) and run the file-size check in steps 5 and 7 too.
`pr_info/steps/step_6.md:71` — low — The layout tree is tested only at the lower limit (`x=0, y=0, w=1, h=1`). The issue asks for one case at each limit, so add a root at `x=100000, y=100000, w=100000, h=100000` that succeeds.
`pr_info/steps/step_1.md:26` — low — `_check_dashboard_size` returns `int`, but every caller (steps 3–5) calls it as a statement and ignores the result. Return `None`, as `_check_zone` does.

**Decisions**:

tasks

- In pr_info/steps/step_1.md, remove `_check_dashboard_size` and its constant from step 1 and introduce them in pr_info/steps/step_3.md, where they get their first caller and their tests, so vulture stays clean after step 1.
- In pr_info/steps/step_1.md (around line 87), parametrize the right-edge and bottom-edge edge-note test cases over `ZONE_TOOLS` so the `{notes}` insertion in `tableau_add_dashboard_filter` and `tableau_add_dashboard_container` is covered too, not just `tableau_add_dashboard_object`.
- In pr_info/steps/step_3.md (around line 49), add the missing 0-as-width test cases: `width=0` for the fixed-size case and `min_width=0` / `max_width=0` for the range case.
- In pr_info/steps/step_5.md (around line 48), add 0-as-width test cases: `new_width=0` and `add_ws_w=0`, next to the existing `new_height=0` case.
- In pr_info/steps/step_2.md (around line 54), give the 'Only `y`' case a concrete value that crosses the edge given the fixture zone (y=6000, h=94000), e.g. `y=10000` → bottom edge note (y + h = 104000 > 100000).
- In pr_info/steps/step_5.md and pr_info/steps/step_7.md, add the file-size check for `dashboards.py` that step 4 already has (run `check_file_size` after the change), so the plan doesn't rely on a stop-and-block rule only in step 4.
- In pr_info/steps/step_6.md (around line 71), add a layout-tree test case at the upper limit: a root at `x=100000, y=100000, w=100000, h=100000` that succeeds, next to the existing lower-limit case.

**Changes**:

applied
applied
applied
applied
applied
applied
applied
applied

## Round 2 — 2026-12-26

**Findings**:

`pr_info/steps/step_4.md:59` — low — The issue asks for one case at each limit for every tool. The custom-layout sheet is tested only at the lower zone limit (`x=0, y=0, w=1, h=1`). Add a sheet at `x=100000, y=100000, w=100000, h=100000` that succeeds, as step 6 now does.
`pr_info/steps/step_5.md:55` — low — `add_ws_*` is tested only at the lower limit (`0/0/1/1`). Add `add_ws_x=100000, add_ws_y=100000, add_ws_w=100000, add_ws_h=100000` that succeeds, so the upper zone limit is covered for this tool too.
`pr_info/steps/step_6.md:46` — low — The second `zip("xywh", (x, y, w, h))` has no `strict=True`, unlike line 44. Ruff `B` is selected, so B905 fires on it. Add `strict=True` in the algorithm.
`pr_info/steps/step_1.md:15` — low — The `architecture.md` line written in step 1 already mentions range checks for sizes, but `_check_dashboard_size` only arrives in step 3. Update that line in step 3, or word step 1's text for zones only.

**Decisions**:

tasks

- In pr_info/steps/step_4.md (around line 59), add a custom-layout test case at the upper zone limit: a sheet at `x=100000, y=100000, w=100000, h=100000` that succeeds, next to the existing lower-limit case.
- In pr_info/steps/step_5.md (around line 55), add a test case at the upper zone limit for `add_ws_*`: `add_ws_x=100000, add_ws_y=100000, add_ws_w=100000, add_ws_h=100000` that succeeds, next to the existing `0/0/1/1` case.
- In pr_info/steps/step_6.md (around line 46), add `strict=True` to the second `zip("xywh", (x, y, w, h))` call in the algorithm, matching line 44, so ruff B905 doesn't fire.

**Changes**:

applied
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
