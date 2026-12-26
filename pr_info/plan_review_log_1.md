# review-plan review log 1

## Round 1 — 2026-12-26

**Findings**:

pr_info/steps/step_1.md:30 — medium — `ReplyCase` can only check that a text is present (`expect`). Three TESTS items need a check that a text is absent: step_4.md:75 (user name never shown), step_6.md:87 (no mark type note on Bar) and step_6.md:88 (no hidden note with `hidden=true`). No step adds such a field, so these tests can't be written with the planned type. Add an `absent: tuple[str, ...] = ()` field and its assert in step 1.
pr_info/steps/step_4.md:57 — medium — The ALGORITHM for `modify_connection` contradicts its WHAT example. The example at step_4.md:36 is `dbname (not set) → 'x'`, but `if old and new else f"{attr} changed"` turns an attribute with no old value into `dbname changed`. Write down the rule for an unset old value, and keep the `changed` form only for the user name.
pr_info/steps/step_9.md:47 — low — The ALGORITHM calls `_replace_same_field_filters(...)  # number removed`, but the existing helper is `worksheet_xml._remove_same_field_filters` and it already returns the removed refs as `list[str]`. Use `bool(removed)` for the verb. Drop "let it return the count" (step_9.md:36): that is an extra change nobody needs.

**Decisions**:

tasks

- In pr_info/steps/step_1.md (around line 30), add an `absent: tuple[str, ...] = ()` field to `ReplyCase` and an assert that none of those texts appear in the reply. This is needed by the TESTS items at step_4.md:75 (user name never shown), step_6.md:87 (no mark type note on Bar) and step_6.md:88 (no hidden note with `hidden=true`).
- In pr_info/steps/step_4.md (ALGORITHM near line 57), make `modify_connection` match the WHAT example at line 36. When the old value is unset, render it as `<attr> (not set) → '<new>'`. Keep the `<attr> changed` form only for the user name.
- In pr_info/steps/step_9.md, replace `_replace_same_field_filters(...)  # number removed` in the ALGORITHM (near line 47) with the existing `worksheet_xml._remove_same_field_filters`, and pick the verb from `bool(removed)` on the `list[str]` it returns. Remove the 'let it return the count' change at line 36.

**Changes**:

applied
applied
applied
applied

## Round 2 — 2026-12-26

**Findings**:

pr_info/steps/step_4.md:60 — medium — The `modify_connection` algorithm treats two different cases the same way. `_shown_value` returns `""` both for an attribute that was never set and for an absolute path ending in a slash, which cuts to nothing (`datasource_info.py`). So a set path whose old value cut to nothing is shown as `(not set)`, and a new value that cuts to nothing comes out as `filename … → ''`. Today such a value is only named (`<attr> changed`). Check for a missing raw value (`conn.get(attr) is None`) before calling `_shown_value`, and keep `<attr> changed` both for the user name and for a value that cuts to nothing.
pr_info/steps/step_6.md:56 — medium — Issue #179 asks for the datasource note in `modify_worksheet` only when the call adds fields. The plan calls `_datasource_note(root, params.datasource_name, ds)` without that condition, so a mark-type-only change in a workbook with two datasources would also name the datasource. Pass the note only when fields are added, and add a `ReplyCase` with `absent=("Datasource:",)` for a `modify_worksheet` call on two datasources that adds no fields (TESTS at step_6.md:91).

**Decisions**:

tasks

- In pr_info/steps/step_4.md (ALGORITHM near line 60), make `modify_connection` check for a missing raw value (`conn.get(attr) is None`) before it calls `_shown_value`. Show `(not set)` only in that case. Keep the `<attr> changed` form for the user name and for any old or new value that `_shown_value` cuts to an empty string.
- In pr_info/steps/step_6.md (near line 56), pass `_datasource_note(root, params.datasource_name, ds)` into the `modify_worksheet` reply only when the call adds fields. In the TESTS near line 91, add a `ReplyCase` with `absent=("Datasource:",)`: a `modify_worksheet` call on a workbook with two datasources that adds no fields.

**Changes**:

applied
applied
applied

## Round 3 — 2026-12-26

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
