# review-plan review log 1

## Round 1 — 2026-12-27

**Findings**:

pr_info/steps/step_1.md:77 — medium — Decision 16 says the same-name refusal lists extract columns "which `field` also accepts". The message lists them as `"table"."column"`, but the matching at step_1.md:61 accepts only the bare column (`col[1] == field`). An LLM that copies a listed entry gets "unknown field". Also, when two tables share a column name, the bare column is still ambiguous and the message doesn't mention `table_name`. Pick one form that `field` (or `field` plus `table_name`) accepts, and add a step-1 test that passes a listed entry back in and resolves.
pr_info/steps/summary.md:31 — low — The summary and step_1.md:18 say `extract_values` imports `workbook_io`, and the architecture doc gets that import rule. But step_1.md:41 lists no `workbook_io` import, and `_parse_workbook` is called by the tool (step_3.md:56), so this module never imports it. As planned, the architecture doc would describe a dependency that doesn't exist.
pr_info/steps/step_1.md:49 — low — The fallback `TableName("Extract", <parent-name>)` for a missing `<relation>` is untested and is a guess. If it names a table that doesn't exist, the Hyper error goes through `_hyper_failure` and reads as a file that can't be read, not as a field problem. Either refuse clearly or add a test for the fallback.
pr_info/steps/step_3.md:46 — low — The issue asks the description to say the tool is "for dashboard design, not for data analysis". The planned text says "For dashboard design: no sums or other conditions" and leaves out "not for data analysis".

**Decisions**:

tasks

- In pr_info/steps/step_1.md (Decision 16 around line 77 and matching around line 61): make the same-name refusal list extract columns in exactly the form `field` accepts. Simplest: list bare column names, and when two tables share a column name, say to pass `table_name` as well. Update the matching description to agree. Add a step-1 test that copies a listed entry from the refusal message back into `field` (with `table_name` when needed) and checks that it resolves.
- In pr_info/steps/summary.md:31 and pr_info/steps/step_1.md:18: remove the claim that `extract_values` imports `workbook_io`, and remove the matching import rule from the planned architecture-doc change. The tool calls `_parse_workbook` (step_3.md:56), so this module does not depend on `workbook_io`.
- In pr_info/steps/step_1.md:49: drop the guessed `TableName("Extract", <parent-name>)` fallback for a missing `<relation>`. Refuse with a clear field-level error instead, and add a step-1 test for that refusal.
- In pr_info/steps/step_3.md:46: change the planned tool description to say it is for dashboard design, not for data analysis, as the issue asks.

**Changes**:

applied
applied
applied
applied
applied
