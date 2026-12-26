# review-plan review log 1

## Round 1 — 2026-12-26

**Findings**:

pr_info/steps/step_1.md:39 — medium — `_PATH_ATTRS` and `_shown` in `tools/workbook.py` decide which connection values the modify reply may show (username hidden, path attributes cut). That breaks the plan's own new architecture rule at step_1.md:21-22 that connection attributes reach a reply only through `datasource_info.py`. It also keeps a second list of path attributes next to the one `_read_datasource` hard-codes (step_2.md ALGORITHM). Fix: move the "showable value" rule into `datasource_info.py` as one helper with one path-attribute list, used by both the modify reply and `_read_datasource`.
pr_info/steps/step_1.md:18 — low — The architecture line added in step 1 says the module covers "extract state; number of calculated fields", but those only arrive in step 2. Either add that part of the line in step 2, or word step 1's line to match what step 1 delivers.

**Decisions**:

tasks

- In pr_info/steps/step_1.md (around line 39), drop the plan for `_PATH_ATTRS` and `_shown` in `tools/workbook.py`. Plan one helper in `datasource_info.py` instead. It decides which connection values a reply may show: username hidden, path attributes cut. It holds the only path-attribute list. Make both the modify reply (step 1) and `_read_datasource` (step 2 ALGORITHM in pr_info/steps/step_2.md) use this helper, so connection attributes reach a reply only through `datasource_info.py`, as the rule at step_1.md:21-22 requires.
- In pr_info/steps/step_1.md (around line 18), make the architecture line describe only what step 1 delivers. Remove 'extract state; number of calculated fields' and have step 2 add that part of the line when it introduces them.

**Changes**:

applied
applied
applied
