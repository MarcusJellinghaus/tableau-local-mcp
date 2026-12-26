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

## Round 2 — 2026-12-26

**Findings**:

pr_info/steps/step_1.md:80 — medium — The modify reply prints `- <attr> changed` whenever the old value is an empty string, because `"(not set)"` is used only when the value is `None` and the check is `old and new`. Tableau often writes empty attributes such as `server=''` and `port=''`, so changing `server` from `''` to `db.example.com` would hide a value the issue says to show: only the user name and paths that cut to nothing should be hidden. Fix: use `"(not set)" if not v` for the old value, and add a TESTS case (old `port=''`, new `5432` → ``- port: `(not set)` → `5432` ``).
pr_info/summary.md:50 — low — The summary says "Every attribute read passes `_shown_value`", but step_2.md:85 reads `<repository-location site>` directly without it. Fix: reword the summary to "every connection attribute", or pass `site` through `_shown_value`.

**Decisions**:

tasks

- In pr_info/steps/step_1.md (around line 80), treat an empty old or new value like a missing one in the modify reply. Use `"(not set)" if not v` instead of checking only for `None`, so a change from `''` shows both values and is not cut to `- <attr> changed`. Hide only the user name and paths that cut to nothing. Add a TESTS case: old `port=''`, new `5432` → ``- port: `(not set)` → `5432` ``.
- In pr_info/summary.md (around line 50), change "Every attribute read passes `_shown_value`" to "every connection attribute read passes `_shown_value`". This matches step_2.md:85, which reads `<repository-location site>` directly.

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
