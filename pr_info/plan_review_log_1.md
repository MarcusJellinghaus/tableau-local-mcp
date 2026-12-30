# review-plan review log 1

## Round 1 — 2026-12-30

**Findings**:

`pr_info/steps/step_1.md:29` — low — The bin message always suggests `ATTR(FLOOR([Amount] / 500) * 500)`, even for a bin on another field or with another size. The bin's own `calculation` already holds its source field and size (`formula`, `size`), so filling them in costs one more format argument and keeps an LLM from copying the wrong field into its calculated field.

**Decisions**:

tasks

- In pr_info/steps/step_1.md (around line 29), change the bin refusal message so it no longer hardcodes `ATTR(FLOOR([Amount] / 500) * 500)`. Build the suggested formula from the bin's own source field and size, taken from its `calculation` element (`formula` and `size` attributes). Specify that the test checks the message names that bin's actual field and size.

**Changes**:

applied
applied

## Round 2 — 2026-12-30

**Findings**:

`pr_info/steps/step_1.md:74` — medium — The bin values come from `bin_calc.get("size")`. A bin made in Tableau with a parameter as its size has `size-parameter` and no `size` attribute (`describe/datasources.py` handles both). The refusal would then suggest `ATTR(FLOOR([Amount] / None) * None)`, which isn't a way that works (Expected 2). Specify a fallback: the parameter reference, or leave the formula out when `size` is missing.

`pr_info/steps/step_1.md:41` — medium — The measure fix says "Leave aggregation out or give one other than 'none'". For the tested case `none:Amount:qk` with `aggregation` omitted, the user already left it out and stays stuck. The text should also say to drop the `none:` prefix, so it names a way that works for every refused input (Expected 2). Pin that wording in the measure case's exact-text test.

**Decisions**:

tasks

- In pr_info/steps/step_1.md (around line 74), add a fallback for bins without a `size` attribute. When the bin's `calculation` has `size-parameter` instead, put the parameter reference in place of the size in the suggested formula. If neither attribute is present, leave the formula out of the message. Add a test case for a parameter-sized bin so the message never contains `None`.
- In pr_info/steps/step_1.md (around line 41), reword the measure refusal message so it also tells the user to drop the `none:` prefix from the field (e.g. use `sum:Amount:qk` or `[Amount]`). That way it gives a fix that works when `aggregation` was already omitted. Pin this wording in the exact-text test for the `none:Amount:qk` case.

**Changes**:

applied
applied
applied

## Round 3 — 2026-12-30

**Findings**:

`pr_info/steps/step_1.md:30` — medium — The bin fix always names `datatype integer`, but `ATTR(FLOOR({source} / {size}) * {size})` is a real number when the bin size is fractional (`tableau_add_bin` keeps a non-integer `bin_size`, e.g. `0.5`) or comes from a real-valued `size-parameter`. Following the hint would then declare the wrong datatype in `tableau_add_calculated_field`. Name `real` whenever the size isn't a whole number or is a parameter.

**Decisions**:

dismiss

**Changes**:

dismiss
