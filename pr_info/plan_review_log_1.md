# review-plan review log 1

## Round 1 — 2026-12-26

**Findings**:

pr_info/steps/step_1.md:60 — low — A connection that has both `one-time-sql` and `initial-sql` with different values gets its own behaviour: the two values are joined by a newline, and the length counts that joined text. No test in the TESTS list covers this, so the behaviour isn't checked.
pr_info/steps/step_1.md:66 — low — In a datasource with several connections, a query without a `connection` attribute would print as `name ():`. The empty-label case should drop the brackets, as the Initial SQL line already does at line 68.
pr_info/steps/step_1.md:57 — low — The ALGORITHM calls `rel.text.strip()` directly. An empty `<relation type='text'/>` has `text = None`, so this needs `(rel.text or "")`; under strict mypy the code as written won't pass.
pr_info/steps/summary.md:78 — low — Step 2 only edits two lines of docs. Under the planning principle "merge tiny steps" it could go into step 1's commit.

**Decisions**:

tasks

- In pr_info/steps/step_1.md TESTS list, add a test for a connection that has both `one-time-sql` and `initial-sql` with different values: assert the two values are joined by a newline and that the reported length counts the joined text.
- In pr_info/steps/step_1.md ALGORITHM (around line 66), when a query has no `connection` attribute (empty label), print `name:` with no empty brackets, the same way the Initial SQL line handles it at line 68. Add a matching test case to the TESTS list.
- In pr_info/steps/step_1.md ALGORITHM (line 57), replace `rel.text.strip()` with `(rel.text or "").strip()` so an empty `<relation type='text'/>` (text = None) is handled and the code passes strict mypy. Add a test case for the empty relation.
- Merge step 2 (the two-line docs edit) into step 1: move its doc changes into pr_info/steps/step_1.md, delete the step 2 file, and update pr_info/steps/summary.md (around line 78) to match.

**Changes**:

applied
applied
applied
applied
applied
