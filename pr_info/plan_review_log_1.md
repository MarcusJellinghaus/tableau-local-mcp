# review-plan review log 1

## Round 1 — 2026-12-26

**Findings**:

The plan is mostly sound. It has three high findings (step 1 breaks the file-size limit, step 2 accepts unions on two levels that the issue says to refuse, and step 3's test for that refusal can pass for the wrong reason) and four medium ones.

pr_info/steps/step_1.md:18 — high — `xml_helpers.py` already has 582 lines. Moving `_value_key` and `_bare_key` into it (about 25 lines with docstrings) takes it past the 600-line limit, which isn't allowlisted. Step 1 can't pass the file-size check as planned: the plan needs to name a way out (trim or split `xml_helpers.py`, or put the helpers in a new small core module with its own import-linter layer).
pr_info/steps/step_2.md:53 — high — In `_set_form`, "only member/range kids, at least one member → mixed" puts a union of members on two levels (no ranges) into "mixed". `new_members` then works on it, but the issue says sets on several levels are an error. "mixed" should also require one level, and anything else should be "other".
pr_info/steps/step_3.md:149 — high — The test "refused: a union on two levels" doesn't say which inputs it sends. With add/remove it passes for the wrong reason (the "only new_members" error for mixed sets). The test should use `new_members` and expect the "form can't be changed" error.
pr_info/steps/step_2.md:34 — medium — The note on unused helpers is wrong. `_member_elems` (used by `tableau_list_sets`) and `_listed` (used by `_check_unused_inputs`) are already used in step 2; only `_find_set` isn't. Decide now to add `_find_set` in step 3 instead of leaving it to the unused-code check.
pr_info/steps/step_3.md:121 — medium — The only schema case for manual sets adds a member to a set made by `tableau_add_set`. The riskiest change, turning a one-member set into a `union` (in place, before a `<desc>`), is never checked against the schema, although the issue requires the changed workbook to be schema-valid. Add a schema check for it, either as a schema case or in the unit test.
pr_info/steps/step_2.md:58 — medium — `_member_datatype` has an empty-union case that isn't handled: "all member on one level" is also true for a union with no children, so `_set_form` returns "members". Step 3 then reads `_member_elems(group)[0]` (step_3.md:85) and fails with IndexError. An empty union should be "other".
pr_info/steps/step_3.md:75 — medium — The "not in the set" error names a single `'<x>'`. The plan doesn't say what happens when several members to remove are missing, nor whether added members are written as given or after `_member_value` normalisation (an input like `"South"` with its quotes). Both decide what gets written and what the error says.

**Decisions**:

tasks

- pr_info/steps/step_1.md:18 — xml_helpers.py is at 582 lines, so adding _value_key and _bare_key would push it past the 600-line limit. Change the plan to put both helpers in a new small core module next to xml_helpers.py. Add that module to the matching layer in .importlinter and list the .importlinter edit in step 1's file changes.
- pr_info/steps/step_2.md:53 — Tighten the _set_form classification. 'mixed' requires that all member/range kids are on a single level. 'members' requires a non-empty union whose members are all on one level. A union across several levels, an empty union, or anything else is 'other'. Update the step's description and its test list to match.
- pr_info/steps/step_2.md:58 — State that an empty union is classified as 'other', so _member_datatype and step 3 never read _member_elems(group)[0] on an empty list. Add a unit test that an empty union is refused with the 'form can't be changed' error.
- pr_info/steps/step_3.md:149 — Specify that the test 'refused: a union on two levels' calls the tool with new_members and asserts the 'form can't be changed' error, so it can't pass through the add/remove 'only new_members' error.
- pr_info/steps/step_2.md:34 — Correct the unused-helpers note: _member_elems and _listed are used in step 2. Move the introduction of _find_set to step 3, where it is first used, so step 2 doesn't add unused code.
- pr_info/steps/step_3.md:121 — Add a schema-validity check for turning a one-member set into a union in place, before an existing <desc>. Use a schema case or a schema assertion in the unit test.
- pr_info/steps/step_3.md:75 — Define two behaviours. (1) When several members to remove are missing, the error lists all of them in one message. (2) Added and removed members are normalised through _member_value before matching and writing. Add tests for both.

**Changes**:

applied
applied
applied
applied
applied
applied
applied
applied
