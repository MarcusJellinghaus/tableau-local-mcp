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

### Step 1: Baseline probe, then clean up `calc_fields.py`

See [step_1.md](./steps/step_1.md)

- [x] Implementation: scratch probe and baseline recorded before any source edit, then `calc_fields.py` header removed and findings fixed
- [x] Quality checks — fix all issues
- [x] Commit message prepared

### Step 2: Clean up `sets.py`

See [step_2.md](./steps/step_2.md)

- [x] Implementation: `sets.py` header removed and findings fixed
- [x] Quality checks — fix all issues
- [x] Commit message prepared

### Step 3: Clean up `parameters.py`

See [step_3.md](./steps/step_3.md)

- [x] Implementation: `parameters.py` header removed and findings fixed
- [x] Quality checks — fix all issues
- [x] Commit message prepared

### Step 4: Clean up `analysis_visuals.py`

See [step_4.md](./steps/step_4.md)

- [ ] Implementation: `analysis_visuals.py` header removed and findings fixed
- [ ] Quality checks — fix all issues
- [ ] Commit message prepared

### Step 5: Clean up `hyper.py`; final verification

See [step_5.md](./steps/step_5.md)

- [ ] Implementation: `hyper.py` header removed and findings fixed; scratch probe files deleted after the commit
- [ ] Quality checks — fix all issues
- [ ] Commit message prepared

## Pull Request

- [ ] PR review: review the full branch diff against the base branch
- [ ] PR summary prepared
