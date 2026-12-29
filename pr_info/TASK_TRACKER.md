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

### Step 1: Shared legend code and placing a legend — [step_1.md](./steps/step_1.md)

- [x] Implementation (tests + production code): `legend_xml.py`, `legend_type` on `tableau_add_dashboard_filter`, legend node types in the layout tree, `tableau_set_legend` text, schema/reply cases and snapshots
- [x] Quality checks — fix all issues
- [x] Commit message prepared

### Step 2: Legend clean-up when an encoding is removed or replaced — [step_2.md](./steps/step_2.md)

- [x] Implementation (tests + production code): `_drop_legends` in `tableau_add_encoding` and `tableau_remove_encoding`, schema/reply cases and snapshot
- [x] Quality checks — fix all issues
- [x] Commit message prepared

### Step 3: Removing a field a legend shows, and the legend field check — [step_3.md](./steps/step_3.md)

- [x] Implementation (tests + production code): legend places in `field_reading._ZONES`, `field_removal._CHANGEABLE` and refusal sentence, legend zones in `checks/structure.zone_findings`
- [x] Quality checks — fix all issues
- [x] Commit message prepared

### Step 4: Docs — [step_4.md](./steps/step_4.md)

- [ ] Implementation: README, architecture, `LLM_TEST_PLAN.md` row DASH-13, `DASH-13` setup in `tests/llm_test_setups.py`
- [ ] Quality checks — fix all issues
- [ ] Commit message prepared

## Pull Request

- [ ] PR review: review the full branch diff against the plan and fix findings
- [ ] PR summary prepared
