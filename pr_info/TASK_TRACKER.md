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

<!-- Tasks populated from pr_info/steps/ by prepare_task_tracker -->

### Step 1: Clean up `custom_sql.py` — [step_1.md](./steps/step_1.md)

- [x] Implementation (verification probe + baseline, then type/lint clean-up of `custom_sql.py`)
- [x] Quality checks — fix all issues
- [x] Commit message prepared

### Step 2: Clean up `field_dependencies.py` — [step_2.md](./steps/step_2.md)

- [x] Implementation (probe confirms baseline, then type/lint clean-up of `field_dependencies.py`)
- [x] Quality checks — fix all issues
- [x] Commit message prepared

### Step 3: Clean up `filters.py`, then remove the probe — [step_3.md](./steps/step_3.md)

- [ ] Implementation (probe confirms baseline, type/lint clean-up of `filters.py`, delete probe and baseline files)
- [ ] Quality checks — fix all issues
- [ ] Commit message prepared

## Pull Request

- [ ] PR review: review the full branch diff against the base branch
- [ ] PR summary prepared
