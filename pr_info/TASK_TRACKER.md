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

### Step 1: Naming rules in `docs/scope.md`, pointer in the architecture doc — [step_1.md](./steps/step_1.md)

- [x] Implementation: rule 2, sections "Naming convention" and "Design rules" in `docs/scope.md`; "words: see Scope" in `docs/architecture/architecture.md`
- [x] Quality checks — fix all issues
- [x] Commit message prepared

### Step 2: Guard test, `docs/workbook-structure.md` and README links — [step_2.md](./steps/step_2.md)

- [x] Implementation: `tests/test_workbook_structure.py` (fails first), then `docs/workbook-structure.md` from the issue #244 draft until it passes, then README links
- [x] Quality checks — fix all issues
- [x] Commit message prepared

## Pull Request

- [ ] PR review: review the full branch diff against `main`
- [ ] PR summary prepared
