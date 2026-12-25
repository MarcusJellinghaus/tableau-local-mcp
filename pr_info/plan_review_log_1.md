# review-plan review log 1

## Round 1 — 2026-12-25

**Findings**:

pr_info/steps/step_1.md:96 — medium — The determinism precondition doesn't test anything. Deleting the baseline between the two runs means the second run just writes a new baseline and returns, so it can never fail. As a result, the `uuid.uuid4` and `PYTHONHASHSEED` fixing is never checked on the unchanged code. Fix: run once to write the baseline, then run again against it without deleting it.
pr_info/steps/step_4.md:62 — medium — The Finish step contradicts the issue in two ways. It allows replacing the client-visible text table when the strings "differ in wording or whitespace", but the issue fixes those eleven texts exactly, so a wording difference should go to `pr_info/.blocked.txt`. It also edits the tracked `pr_info/steps/summary.md` while the step's commit contains only `worksheets_combo.py`, which leaves an uncommitted change.
pr_info/steps/summary.md:23 — low — The summary says the nested helpers, including `_build_shelf`, get a `Returns:` section. Step 1 gives `_build_shelf` only type hints and `refs: list[str]` and no docstring, which is enough because DOC201 doesn't fire without a docstring. The two files disagree.

**Decisions**:

tasks

- In pr_info/steps/step_1.md (around line 96), rewrite the determinism precondition so it can actually fail: run once to write the baseline, then run a second time against that baseline without deleting it, and confirm the second run matches. This checks the uuid.uuid4 and PYTHONHASHSEED fixing on the unchanged code.
- In pr_info/steps/step_4.md (around line 62), change the Finish step so the eleven client-visible texts must match the issue exactly. Any difference in wording or whitespace must be written to pr_info/.blocked.txt instead of replacing the text table. Also remove the instruction to edit pr_info/steps/summary.md in that step, or add summary.md to that step's commit, so no uncommitted change is left behind.
- In pr_info/steps/summary.md (around line 23), make the summary match step 1: _build_shelf gets type hints and `refs: list[str]` only, with no docstring, so it has no `Returns:` section. Remove _build_shelf from the list of nested helpers that get a `Returns:` section.

**Changes**:

applied
applied
applied
applied
