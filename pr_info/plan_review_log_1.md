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

## Round 2 — 2026-12-26

**Findings**:

pr_info/steps/step_1.md:61 — medium — The "already taken" check is written as `other caption lower`, but `other.get("caption")` is `None` for a datasource with no caption, such as the `Parameters` datasource that most real workbooks have. Calling `.lower()` on it raises `AttributeError`, so every rename in such a workbook would fail with `Error: AttributeError…`. No test covers this, because `_RENAME_TWB` has no `Parameters` datasource (line 132) and both of its datasources have captions. Fix: use `(other.get("caption") or "")` in the algorithm, and add a test that renames successfully in a workbook that also has a datasource without a caption, e.g. a variant with a `Parameters` datasource.

**Decisions**:

tasks

- In pr_info/steps/step_1.md (around line 61), change the "already taken" check so it reads a missing caption as an empty string, e.g. `(other.get("caption") or "").lower()`. Without this, a datasource with no caption (such as `Parameters`) raises AttributeError.
- In pr_info/steps/step_1.md (near the `_RENAME_TWB` fixture, around line 132), add a test that renames a datasource in a workbook that also has a datasource with no caption (e.g. a `Parameters` datasource). Assert that the rename succeeds and the captions are updated.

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
