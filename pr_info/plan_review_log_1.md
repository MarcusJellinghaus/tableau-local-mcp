# review-plan review log 1

## Round 1 — 2026-12-26

**Findings**:

pr_info/steps/step_1.md:150 — medium — The plan says `new_caption` is stripped before it is stored, but only the refusal side is tested (`""`, `"   "`). Add a success case, e.g. "demo" → "  Sales  ", that checks every `federated.demo` caption is exactly `Sales`. Without it, storing the raw string with its spaces still passes the tests.
pr_info/steps/step_1.md:159 — low — The case-change test ("demo" → "Demo") only checks that the call succeeds. It should also check that all `federated.demo` captions are `Demo`, so the exclusion of the datasource itself is tested on its result, not only on its reply.

**Decisions**:

tasks

- In pr_info/steps/step_1.md (around line 150), add a success test case: rename caption "demo" to "  Sales  " and assert every `federated.demo` caption in the resulting workbook is exactly `Sales` (stripped), so storing the unstripped string would fail the test.
- In pr_info/steps/step_1.md (around line 159), extend the case-change test ("demo" -> "Demo") to assert that all `federated.demo` captions in the resulting workbook are `Demo`, not only that the call succeeds.

**Changes**:

applied
applied
applied
