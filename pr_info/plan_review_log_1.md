# review-plan review log 1

## Round 1 — 2026-12-26

**Findings**:

`pr_info/steps/step_1.md:112` — medium — The issue requires that describe and query unpack only the chosen extract, but no step tests it. Add to the "each name chosen" test: after resolving one name, the other entry is not in `context.hyper_extracts[key][2]` and has no file on disk. The no-choice error case should unpack nothing.
`pr_info/steps/step_1.md:55` — low — The ALGORITHM gives no message for "`extract_name` given for a `.hyper` file", while the plan requires every new message to avoid "does not exist" and "syntax error". Give the exact text, e.g. "extract_name applies only to a .twbx; '<base>' is a .hyper file", so the query hint rule is checked against a known string.
`pr_info/steps/step_1.md:94` — low — Step 1 adds the `make_hyper` fixture but nothing uses it until step 2. That is groundwork in a step that doesn't need it, and vulture may flag it as unused. Add it in step 2, where the list tests first use it.
`pr_info/steps/step_2.md:47` — low — The ALGORITHM assumes that opening an entry whose bytes are not a Hyper file raises `HyperException` from `Connection`. The "names that entry" test depends on that, so tell the implementer to confirm it with a scratch probe first. If Hyper raises another exception type, the error would not name the entry.

**Decisions**:

tasks

- In pr_info/steps/step_1.md (around line 112), extend the "each name chosen" test: after resolving one extract name, assert the other entry is not in context.hyper_extracts[key][2] and has no unpacked file on disk. Also add to the no-choice error case an assertion that nothing was unpacked.
- In pr_info/steps/step_1.md (around line 55), give the exact error message for an extract_name passed with a .hyper file, e.g. "extract_name applies only to a .twbx; '<base>' is a .hyper file". It must contain neither "does not exist" nor "syntax error", so the query hint rule is checked against a known string.
- Move the make_hyper fixture from pr_info/steps/step_1.md (around line 94) to pr_info/steps/step_2.md, so it is introduced where the list tests first use it.
- In pr_info/steps/step_2.md (around line 47), tell the implementer to confirm with a scratch probe, before writing the "names that entry" test, that opening non-Hyper bytes with Connection raises HyperException. If it raises a different exception type, catch that type too so the error still names the entry.

**Changes**:

applied
applied
applied
applied
applied

## Round 2 — 2026-12-26

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
