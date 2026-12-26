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

### Step 1: Right references and dependency columns for fields stored only in the connection — [step_1.md](./steps/step_1.md)

- [x] Implementation (tests + production code): `_field_column`, `_field_candidates`, `_resolve_field_full`, `_add_dependencies` (delete `_dependency_column`), architecture doc, new `tests/tools/test_sample_fields.py`
- [x] Quality checks — fix all issues
- [x] Commit message prepared

### Step 2: `_find_column_in_ds` finds fields stored only in the connection; property tools stay "not found" — [step_2.md](./steps/step_2.md)

- [x] Implementation (tests + production code): `_find_column_in_ds` on `_field_candidates`, new `_find_own_column` used by the seven #95 tools, architecture doc
- [x] Quality checks — fix all issues
- [x] Commit message prepared

### Step 3: The window of a duplicated worksheet is not maximized — [step_3.md](./steps/step_3.md)

- [x] Implementation (tests + production code): `tableau_duplicate_worksheet` drops `maximized` from the copied window
- [x] Quality checks — fix all issues
- [x] Commit message prepared

## Pull Request

- [ ] PR review: review the full branch diff against the base branch and address findings
- [ ] PR summary prepared
