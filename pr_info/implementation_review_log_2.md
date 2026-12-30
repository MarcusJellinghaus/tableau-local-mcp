# review-implementation review log 2

## Round 1 — 2026-12-30

**Findings**:

`.claude/skills/tableau_ui_test/SKILL.md:37` — high — Step 5 now skips the cost question whenever a test run already has a tracker, not only in list mode. Line 24 repeats this. `--round 2` always has a tracker, so round 2 rebuilds every workbook (section 7 step 3) without asking about cost. A continued run whose later rows have an empty `Workbook` column (batches of at most 20, section 4 step 1) also builds those workbooks without asking. With an API key that is real money spent without consent. The issue allows the announcement-only form for list mode alone and says test runs "otherwise stay as they are". Fix: keep the cost question whenever the session will create workbooks, and skip it only when no new workbooks are needed.
`.claude/skills/tableau_ui_test/SKILL.md:123` — medium — Section 7 step 2 skips "a row whose `Round 2` column is already filled", but the tracker example (line 65) puts `todo` in the `Round 2` column of a `wrong` row that is due for round 2. Read literally, a round-2 session skips exactly the cases it should look at. Fix: skip only rows whose `Round 2` column holds a result other than `todo`.

**Decisions**:

tasks

- In .claude/skills/tableau_ui_test/SKILL.md step 5 (line 37) and the matching sentence at line 24: keep the cost question whenever the session will create workbooks. That covers `--round 2`, which rebuilds workbooks in section 7 step 3, and continued runs whose rows have an empty `Workbook` column. Skip the question (announcement only) only in list mode or when no new workbooks are needed.
- In .claude/skills/tableau_ui_test/SKILL.md section 7 step 2 (line 123): skip only rows whose `Round 2` column holds a result other than `todo`, so `todo` rows (as in the tracker example at line 65) still get their round-2 check.

**Changes**:

applied
applied
applied

## Round 2 — 2026-12-30

**Findings**:

`.claude/skills/tableau_ui_test/SKILL.md:123` — medium — Section 7 now skips every row whose `Round 2` column holds anything other than `todo`. So a case that is `wrong` in round 2 never gets looked at again, even after its reopened issue is fixed. Step 3's rebuild mark also blocks new workbooks once it is set, whatever `<sha>` it holds. Step 6 finishes the run only when every case is `ok` or `not testable`, so after one failed fix the run can never finish and the epic is never offered for closing. Before this branch, step 2 picked rows by their Round 1 result and the issue's state, so a re-fixed case was looked at again. Fix: still pick a `wrong` row in the `Round 2` column again once its issue is closed again. Rebuild when the mark's `<sha>` is older than the merged fixes.

**Decisions**:

tasks

- In .claude/skills/tableau_ui_test/SKILL.md section 7 step 2 (line 123): pick a row whose `Round 2` column is `todo`. Also pick a row whose `Round 2` column is `wrong` once its reopened issue is closed again. Skip only rows whose `Round 2` result is `ok` or `not testable`, or whose `wrong` issue is still open. In section 7 step 3, rebuild workbooks when the rebuild mark's `<sha>` is older than the merged fixes, not just when the mark is missing. A re-fixed case then gets a fresh workbook and can reach `ok`, which lets step 6 finish the run.

**Changes**:

applied
applied

## Round 3 — 2026-12-30

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
