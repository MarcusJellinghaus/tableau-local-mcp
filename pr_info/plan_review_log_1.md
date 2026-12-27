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

## Round 2 — 2026-12-27

**Findings**:

pr_info/steps/step_1.md:102 — medium — Decision 7 names four refusals with the same message: calculated field, bin, group and set. The tests cover only a calculated field and a set (`<group>`). Add a bin (`calculation class='bin'`) and a group (`class='categorical-bin'`), for example as a parametrized case, so the issue's "refusals of decision 7" test is complete.
pr_info/steps/step_1.md:82 — medium — If no datasource's hyper connection `dbname` matches the chosen entry (for example an absolute or stale `dbname`), every datasource except `Parameters` is skipped. The reply is then `No field '<field>' in extract '<entry>'. Available: ` with an empty list, which reads like a field typo. Give that case its own clear refusal (no datasource of the workbook uses this extract) and add a step-1 test for it.
pr_info/steps/step_2.md:78 — low — "always: `values longer than 100 characters are cut…`" can be read as adding the cut note to every reply. The summary (summary.md:68) and decision 10 add it only when a value was cut. Reword it to "when a value was cut, with or without a search", and add a test that a reply with no long values has no cut note.

**Decisions**:

tasks

- In pr_info/steps/step_1.md (Decision 7 tests, around line 102): extend the refusal tests so they cover all four cases with the same message: calculated field, bin (`calculation class='bin'`), group (`class='categorical-bin'`) and set (`<group>`). A parametrized test is fine.
- In pr_info/steps/step_1.md (around line 82): when no datasource's hyper connection `dbname` matches the chosen extract entry, refuse with a separate clear message saying that no datasource of the workbook uses this extract, instead of the 'No field ... Available: ' message with an empty list. Add a step-1 test for this case.
- In pr_info/steps/step_2.md:78: change 'always' so the cut note is added only when a value was cut (with or without a search), matching summary.md:68 and decision 10. Add a test that a reply with no long values has no cut note.

**Changes**:

applied
applied
applied
applied

## Round 3 — 2026-12-27

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
