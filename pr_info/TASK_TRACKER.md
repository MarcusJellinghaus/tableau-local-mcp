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

### Step 1: Probe + baseline; clean up `worksheets_create.py`

See [step_1.md](./steps/step_1.md)

- [x] Implementation (scratch probe + baseline on unchanged code, then `worksheets_create.py` clean-up)
- [x] Quality checks — fix all issues
- [x] Commit message prepared

### Step 2: Clean up `worksheets_modify.py`

See [step_2.md](./steps/step_2.md)

- [x] Implementation (probe rerun + `worksheets_modify.py` clean-up)
- [x] Quality checks — fix all issues
- [x] Commit message prepared

### Step 3: Clean up `worksheets_manage.py`

See [step_3.md](./steps/step_3.md)

- [x] Implementation (probe rerun + `worksheets_manage.py` clean-up)
- [x] Quality checks — fix all issues
- [x] Commit message prepared

### Step 4: Clean up `worksheets_combo.py`; final text-diff check

See [step_4.md](./steps/step_4.md)

- [ ] Implementation (probe rerun + `worksheets_combo.py` clean-up, confirm the eleven client-visible texts, delete scratch files)
- [ ] Quality checks — fix all issues
- [ ] Commit message prepared

## Pull Request

- [ ] PR review: review the full branch diff against `main`
- [ ] PR summary prepared (include the old → new client-visible text list from `summary.md`)
