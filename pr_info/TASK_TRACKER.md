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

### Step 1: Before/after probe and clean-up of `workbook.py` — [step_1.md](./steps/step_1.md)

- [x] Implementation: write the scratch probe and record the baseline, then clean up `workbook.py`
- [x] Quality checks — fix all issues
- [x] Commit message prepared

### Step 2: Clean-up of `field_properties.py` — [step_2.md](./steps/step_2.md)

- [x] Implementation: clean up `field_properties.py`, probe shows no behaviour diff
- [x] Quality checks — fix all issues
- [x] Commit message prepared

### Step 3: Clean-up of `field_organization.py` — [step_3.md](./steps/step_3.md)

- [x] Implementation: clean up `field_organization.py`, probe shows no behaviour diff
- [x] Quality checks — fix all issues
- [x] Commit message prepared

### Step 4: Clean-up of `groups_bins.py` — [step_4.md](./steps/step_4.md)

- [ ] Implementation: clean up `groups_bins.py`, probe shows no behaviour diff
- [ ] Quality checks — fix all issues
- [ ] Commit message prepared

### Step 5: Clean-up of `filters_worksheet.py` — [step_5.md](./steps/step_5.md)

- [ ] Implementation: clean up `filters_worksheet.py`, probe shows no behaviour diff
- [ ] Quality checks — fix all issues
- [ ] Commit message prepared

### Step 6: Clean-up of `filters_datasource.py` — [step_6.md](./steps/step_6.md)

- [ ] Implementation: clean up `filters_datasource.py`, probe shows no behaviour diff
- [ ] Quality checks — fix all issues
- [ ] Commit message prepared

### Step 7: Clean-up of `sorts.py` — [step_7.md](./steps/step_7.md)

- [ ] Implementation: clean up `sorts.py`, probe shows no behaviour diff
- [ ] Quality checks — fix all issues
- [ ] Commit message prepared

### Step 8: `.claude/CLAUDE.md` rule and final verification — [step_8.md](./steps/step_8.md)

- [ ] Implementation: drop the sentence from `.claude/CLAUDE.md`, run the final verification, delete the scratch probe files
- [ ] Quality checks — fix all issues
- [ ] Commit message prepared

## Pull Request

- [ ] PR review: review the full branch diff against the plan and `summary.md`
- [ ] PR summary prepared, listing the client-visible changes old → new
