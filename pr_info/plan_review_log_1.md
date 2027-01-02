# review-plan review log 1

## Round 1 — 2027-01-02

**Findings**:

`pr_info/steps/step_2.md:27` — medium — `_bin_order` is specified to return `tuple[bool, int]` with only `%null%` handled, but step 2 keeps and tests stored values that are not whole numbers (line 95-96), and line 73 sorts every entry with it; an `int()` parse would raise on them. Specify where non-integers sort (e.g. after the numbers, as text).
`pr_info/steps/step_2.md:61` — low — The "definition missing" branch runs whenever `_plain_bin` returns None, which includes `min:`, `cnt:` and `sum:` instances; state that it applies only to `[none:…]` instances, or a `min:` filter of a missing bin could show `bin number n`.

**Decisions**:

tasks

- In pr_info/steps/step_2.md (around line 27, with the tests at lines 95-96 and the sort at line 73), specify how `_bin_order` handles stored values that are not whole numbers: they must not be parsed with `int()` in a way that raises. State where they sort, e.g. after the numbers, as text, and adjust the return type to match.
- In pr_info/steps/step_2.md (around line 61), state that the 'definition missing' branch applies only to `[none:…]` instances, so a `min:`, `cnt:` or `sum:` filter on a missing bin is not shown as `bin number n`.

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
