# review-implementation review log 1

## Round 1 — 2026-12-27

**Findings**:

`tests/schema_cases/test_pair_cases.py:212` — medium — The 5 pairs that end in a refusal pass on any `ToolFailure`. The remove and create tools raise that same exception for "not found", so a pair can pass on the wrong refusal while testing nothing. Give each pair the refusal text it expects (e.g. "still in use", the name clash) and pass it to `pytest.raises(ToolFailure, match=...)`.

**Decisions**:

tasks

- In tests/schema_cases/test_pair_cases.py (around line 212), give each of the 5 pairs that end in a refusal the refusal text it expects (e.g. the 'still in use' message for removals, the name-clash message for creates), store it in the pair definition, and assert it via pytest.raises(ToolFailure, match=...) so a pair cannot pass on an unrelated refusal such as 'not found'.

**Changes**:

applied
applied

## Round 2 — 2026-12-27

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
