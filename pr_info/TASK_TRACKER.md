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

### Step 1: Probe baseline + clean up `dashboards.py` — [step_1.md](./steps/step_1.md)

- [x] Implementation: write scratch probe and capture baseline, then clean up `dashboards.py` until the probe passes
- [x] Quality checks — fix all issues
- [x] Commit message prepared

### Step 2: Clean up `dashboard_layout.py` — [step_2.md](./steps/step_2.md)

- [ ] Implementation: extend probe `CLEANED` set, then clean up `dashboard_layout.py` until the probe passes
- [ ] Quality checks — fix all issues
- [ ] Commit message prepared

### Step 3: Clean up `actions.py`; remove the probe — [step_3.md](./steps/step_3.md)

- [ ] Implementation: extend probe `CLEANED` set, clean up `actions.py` until the probe passes, then delete probe and baseline
- [ ] Quality checks — fix all issues
- [ ] Commit message prepared

## Pull Request

- [ ] PR review: review the full branch diff against the summary and step files
- [ ] PR summary prepared, including the twelve client-visible texts old → new
