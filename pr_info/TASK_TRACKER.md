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

### Step 1: a measure the sheet uses stays in Measure Values — [step_1.md](./steps/step_1.md)

- [x] Implementation: unit tests in `tests/test_field_uses_scan.py`, repair pass in `_measure_values`, docstring and architecture doc
- [x] Quality checks — fix all issues
- [x] Commit message prepared

### Step 2: the sample keeps both measures when Sheet 1 also sorts, filters or colours by Amount — [step_2.md](./steps/step_2.md)

- [ ] Implementation: tool tests for describe, field dependencies and the calculated-field removal refusal on `demo.twbx`
- [ ] Quality checks — fix all issues
- [ ] Commit message prepared

## Pull Request

- [ ] PR review: review the full branch diff against the base branch and address findings
- [ ] PR summary prepared
