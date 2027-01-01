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

## Round 2 — 2027-01-01

**Findings**:

`pr_info/steps/step_3.md:28` — medium — The "`No change` by tree hash" approach fails for Label: `_set_mark_labels(pane, True)` removes `mark-labels-show` and appends it again at the end of the mark style rule. If any other `<format>` follows it, repeating the same label field reorders the XML, so the workbook is stored and the reply says `Added` although nothing changed, against the issue's "same field again" rule. The step should leave mark labels untouched when they are already shown, and add a TESTS case: the same label again with another mark format after `mark-labels-show` gives `No change`.

**Decisions**:

tasks

- In pr_info/steps/step_3.md (around line 28), specify that the Label path leaves mark labels untouched when they are already shown (do not call `_set_mark_labels(pane, True)` in a way that removes and re-appends `mark-labels-show`), so repeating the same label field yields `No change`. Add a TESTS case: applying the same label again, with another mark `<format>` following `mark-labels-show` in the mark style rule, gives `No change`.

**Changes**:

applied
applied

## Round 3 — 2027-01-01

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
