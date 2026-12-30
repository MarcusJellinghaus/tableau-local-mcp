# review-implementation review log 1

## Round 1 — 2026-12-30

**Findings**:

.claude/skills/tableau_ui_test/SKILL.md:173 — medium — The per-check folder rule and the shared-file rule contradict each other. A file that several checks share sits in one check's folder. That folder is deleted after that check is ticked, so the shared file is gone before the next check uses it. The text should say which folder holds the shared file, or that deleting that folder waits for the last check that uses it.
.claude/skills/tableau_ui_test/SKILL.md:206 — low — "Stopping" says that after releasing screen control the worker asks for `/clear`. It doesn't mention the issue proposal for a bug found in a list, which must come before `/clear` (line 226). A worker that follows only "Stopping" skips the proposal, and the bug is lost because the workbook is deleted.
.claude/skills/tableau_ui_test/SKILL.md:80 — low — The locked-screen pointer sits only in the quit step (4.2.3). Switching sheets happens while looking (4.2.2), and line 205 says that also needs an unlocked screen. A test run can hit a locked screen there and find no pointer.

**Decisions**:

tasks

- In .claude/skills/tableau_ui_test/SKILL.md around line 173, resolve the contradiction between the per-check folder rule and the shared-file rule: state that a file shared by several checks lives in the folder of the first check that uses it, and that this folder is deleted only after the last check that uses the file is ticked.
- In the 'Stopping' section of .claude/skills/tableau_ui_test/SKILL.md around line 206, add that, after releasing screen control, the worker must post the issue proposal for any bug found in a list (as line 226 requires) before asking for `/clear`.
- In .claude/skills/tableau_ui_test/SKILL.md step 4.2.2 around line 80, add the same locked-screen pointer that step 4.2.3 has, because switching sheets while looking also needs an unlocked screen (line 205).

**Changes**:

applied
applied
applied
applied

## Round 2 — 2026-12-30

**Findings**:

Review done; one minor gap found.

.claude/skills/tableau_ui_test/SKILL.md:173 — low — The shared-file rule deletes the first check's folder "only after the last check in this session that uses the file is ticked". If that last check ends as `not testable`, it is posted but never ticked, so under this wording the folder is never deleted. The general rule a few sentences earlier in the same paragraph says "ticked, or posted if `not testable`"; the shared-file sentence should say the same.

**Decisions**:

tasks

- In .claude/skills/tableau_ui_test/SKILL.md around line 173, change the shared-file sentence so the first check's folder is deleted only after the last check in this session that uses the file is ticked, or posted if `not testable`. This matches the general rule earlier in the same paragraph.

**Changes**:

applied
applied

## Round 3 — 2026-12-30

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
