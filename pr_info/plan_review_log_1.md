# review-plan review log 1

## Round 1 — 2026-12-30

**Findings**:

pr_info/steps/step_2.md:53 — high — The new reading note puts `` `tool(input, input?)` `` on the page. The planned `_CALL` regex (`` `([a-z_]+)\(([^`()]*)\)` ``) matches that text, so the test looks up `tableau_tool` and fails with "tool: no such tool". Step 2 can't reach green as written. Fix: write the notation example so the regex skips it (e.g. `` `tool(…)` `` written outside backticks, or a placeholder with a character outside `[a-z_]`), or exclude it explicitly in the test.
pr_info/steps/step_2.md:58 — medium — "The 'Find and read' table stays as it is" keeps calls like `list_fields()`, `describe_workbook()` and `list_filters()` with no closing `…`, although those tools have more inputs (e.g. `list_fields(name?)` on the same row). Under the issue's fixed notation, a call without `…` reads as "no other inputs", so the page contradicts its own reading note. Fix: add `…` to these calls, or say that the "List all" column shows the call without its optional inputs.
pr_info/steps/step_2.md:81 — low — "Write the ellipsis in Python as `"…"`, not as a literal character" contradicts itself: `"…"` is the literal character. Other tests in the repo use the literal `…`, and ruff doesn't select RUF001. Fix: allow the literal, or name `"\u2026"` if an escape was meant.
pr_info/steps/step_3.md:22 — low — Step 3 is only two one-line README edits. Planning principles say to merge tiny steps, so it could go into step 2, which creates the page it links to.

**Decisions**:

tasks

- In pr_info/steps/step_2.md (around line 53), rewrite the reading-note notation example so the planned `_CALL` regex (`` `([a-z_]+)\(([^`()]*)\)` ``) does not match it. Either use a placeholder name containing a character outside [a-z_], or put the example outside backticks. Otherwise, tell the test to exclude it explicitly. The test must not look up a tool named `tool`.
- In pr_info/steps/step_2.md (around line 58), change the instruction that the 'Find and read' table stays as it is. Calls such as `list_fields()`, `describe_workbook()` and `list_filters()` stand for tools that take more inputs, so under the fixed notation they need a closing `…`. Either add `…` to those calls, or add a note that the 'List all' column shows each call without its optional inputs.
- In pr_info/steps/step_2.md (around line 81), fix the self-contradictory instruction about writing the ellipsis in Python. Allow the literal `…` character, as other tests in the repo do and ruff does not select RUF001.
- Merge pr_info/steps/step_3.md (the two one-line README edits) into step 2, which creates the page those edits link to. Delete step_3.md and update any step numbering or references to it in the other plan files.

**Changes**:

applied
applied
applied
applied
applied

## Round 2 — 2026-12-30

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
