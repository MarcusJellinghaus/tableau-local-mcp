# Task Status Tracker

## Instructions for LLM

This tracks **Feature Implementation** consisting of multiple **Tasks**.

**Summary:** See [summary.md](./steps/summary.md) for implementation overview.

**How to update tasks:**

1. Change [ ] to [x] when implementation step is fully complete (code + checks pass)
2. Change [x] to [ ] if task needs to be reopened
3. Add brief notes in the linked detail files if needed
4. Keep it simple - just GitHub-style checkboxes

**Task format:**

- [x] = Task complete (code + all checks pass)
- [ ] = Task not complete
- Each task links to a detail file in steps/ folder

---

## Tasks

### Step 1: Column names from the query result

See [step_1.md](./steps/step_1.md)

- [x] Implementation (tests + production code): header names from `result.schema.columns`, delete `_extract_column_names_from_sql`, add `test_header_names_come_from_the_result`
- [x] Quality checks — fix all issues
- [x] Commit message prepared

### Step 2: Cell formatting without thousands separators

See [step_2.md](./steps/step_2.md)

- [ ] Implementation (tests + production code): add `_format_cell`, use it in the row loop, add `test_format_cell`, update `test_large_sort_still_works`
- [ ] Quality checks — fix all issues
- [ ] Commit message prepared

## Pull Request

- [ ] PR review: review the full branch diff against the plan and fix findings
- [ ] PR summary prepared
