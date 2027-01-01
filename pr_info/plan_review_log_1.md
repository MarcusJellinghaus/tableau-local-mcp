# review-plan review log 1

## Round 1 — 2027-01-01

**Findings**:

`pr_info/steps/step_2.md:35` — medium — Calculated fields are read only from `column`/`using` of `_SORT_TAGS`, which excludes `shelf-sorts/shelf-sort-v2` (`measure-to-sort-by`, `dimension-to-sort`). A calculated field used only by such a sort goes unmarked, although the issue counts sorts as direct placement. The step should read those two attributes too and add a TESTS case for a shelf sort by a calculated field.

**Decisions**:

tasks

- In pr_info/steps/step_2.md (around line 35), extend the step so calculated fields used by a sort are also read from the `measure-to-sort-by` and `dimension-to-sort` attributes of `shelf-sorts/shelf-sort-v2`, in addition to `column`/`using` of `_SORT_TAGS`, and add a TESTS case in that step for a calculated field used only by a shelf sort, expecting it to be marked as directly placed.

**Changes**:

applied
applied
