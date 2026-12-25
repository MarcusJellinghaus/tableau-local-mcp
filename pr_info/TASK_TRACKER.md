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

### Step 1: Move encoding tools to `tools/encodings.py` — [step_1.md](./steps/step_1.md)

- [x] Implementation (move with `move_symbol`, hand edits, `tests/test_round_trips.py` references)
- [x] Quality checks — fix all issues
- [x] Commit message prepared

### Step 2: Move formatting tools to `tools/formatting.py` — [step_2.md](./steps/step_2.md)

- [x] Implementation (move with `move_symbol`, hand edits, `tests/test_round_trips.py` references)
- [x] Quality checks — fix all issues
- [x] Commit message prepared

### Step 3: Move the theme tool to `tools/themes.py` — [step_3.md](./steps/step_3.md)

- [x] Implementation (move with `move_symbol`, hand edits)
- [x] Quality checks — fix all issues
- [x] Commit message prepared

### Step 4: Move reference line, annotation and totals tools to `tools/annotations.py` — [step_4.md](./steps/step_4.md)

- [x] Implementation (move with `move_symbol`, delete stray `server` import, hand edits)
- [x] Quality checks — fix all issues
- [x] Commit message prepared

### Step 5: Move the set-tooltip tool into `tools/tooltips.py` — [step_5.md](./steps/step_5.md)

- [x] Implementation (move with `move_symbol`, hand edits)
- [x] Quality checks — fix all issues
- [x] Commit message prepared

## Pull Request

- [ ] PR review: compact diff of the whole branch shows only moves, imports and the allowed hand edits
- [ ] PR summary prepared
