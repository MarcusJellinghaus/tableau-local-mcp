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

## Round 2 — 2026-12-26

**Findings**:

pr_info/steps/step_1.md:31 — medium — The WHAT docstring puts the summary on two lines with no blank line after it. Ruff `D` is selected with the google convention, so D205 ("1 blank line required between summary line and description") fails, and the HOW rule "exactly the two sentences" leaves the implementer no stated fix. Fix: put both sentences on one line (E501 is ignored), or put a blank line between them, and say which.
pr_info/steps/step_1.md:122 — low — The issue decides that an empty Initial SQL value isn't reported, but no test checks it. Fix: add `one-time-sql=''` or a whitespace-only `initial-sql` on a connection to the "Nothing found" case, so the reply must stay `No Custom SQL or Initial SQL found.`

**Decisions**:

tasks

- In pr_info/steps/step_1.md (around line 31), change the WHAT docstring so it passes ruff D205: put both summary sentences on one line (E501 is ignored), and update the HOW rule "exactly the two sentences" so it says they go on a single line.
- In pr_info/steps/step_1.md (around line 122), extend the "Nothing found" test case with a connection that has `one-time-sql=''` or a whitespace-only `initial-sql`, and assert the reply is still `No Custom SQL or Initial SQL found.`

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
