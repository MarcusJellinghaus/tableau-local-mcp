# review-plan review log 1

## Round 1 — 2027-01-02

**Findings**:

pr_info/steps/step_3.md:46 — medium — `_tree_worksheet` passes `repr(name)` to `_worksheet_named` for a missing, empty or non-text name. A node without `worksheet_name` then gives `'None'`, which silently matches a worksheet named "None" in any case, and an empty name gives the doubled-quote message `Worksheet '''' not found`. Require the step to raise for such names first (with the available worksheet names) and call `_worksheet_named` only for a non-empty string, with a test for the missing-name node.
pr_info/steps/step_6.md:24 — low — `tools/sorts.py` has a third `"No matching sorts found."` raise (`view is None`, before `_removal_target`) that "use it for `nothing=` and for the later raise" misses, so it would keep no next step. The step should cover every raise of each message.
pr_info/steps/summary.md:31 — low — Steps 2 to 9 all add their tests to the single file `tests/test_next_steps.py` (groups a to j plus name taken), which can pass the 600-line limit. The plan should say to split it into a second file when it nears the limit.

**Decisions**:

tasks

- In pr_info/steps/step_3.md, require `_tree_worksheet` to raise for a missing, empty or non-text `worksheet_name`, listing the available worksheet names, and to call `_worksheet_named` only with a non-empty string (never `repr(name)`). Add a test for a node without `worksheet_name`.
- In pr_info/steps/step_6.md, require every `"No matching sorts found."` raise in `tools/sorts.py` to carry the next step, including the `view is None` raise before `_removal_target`. Apply the same rule to every raise of each message the step covers.

**Changes**:

applied
applied
applied

## Round 2 — 2027-01-02

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
