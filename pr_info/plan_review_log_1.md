# review-plan review log 1

## Round 1 — 2026-12-27

**Findings**:

pr_info/steps/step_2.md:49 — medium — `table calculation` and `parameter values` are put in the "no tool can change it" group. The issue lists only a fixed set of places that no tool can change, and neither of these is in that list. The issue's Refuse row names "table calculation addressing" and "parameters bound to a field" as ordinary refusals. Both can also be fixed with existing tools: take the instance off the shelf, or run `tableau_remove_parameter` on the bound parameter. Move both pairs into `_CHANGEABLE`, or record why they are left out.
pr_info/steps/step_2.md:52 — low — The plan treats an action use as changeable when any workbook-level action has the same caption. A datasource-level action that shares its caption with a workbook action would then be labelled changeable, although the issue says datasource-level actions can't be changed by any tool. Base the decision on where the action actually sits, or add a test that covers a caption shared by both kinds of action.
pr_info/steps/step_3.md:20 — low — Nothing checks that `_CLEANUP` covers every `describes` and `organised in` place that `_find_uses` reports. A `describes` place missing from the table would leave a dangling reference with no test failing. Add one test that puts the field in every `describes` place from `_PLACES`/`_FORMATS` and checks that none of them is left after `_remove_unused`.
pr_info/steps/step_4.md:46 — low — `run_tool` is defined in `tests/conftest.py`, not `tests/tools/conftest.py`.
pr_info/steps/step_8.md:19 — low — The PAR-05 setup depends on whether `demo.twbx` already has a Parameters datasource, and the plan leaves that to the implementer. Check the sample now (its README or contents) and plan one path.

**Decisions**:

tasks

- In pr_info/steps/step_2.md (~line 49), move the `table calculation` and `parameter values` pairs out of the 'no tool can change it' group and into `_CHANGEABLE`. The issue's Refuse row treats 'table calculation addressing' and 'parameters bound to a field' as ordinary refusals, and existing tools can fix both: take the instance off the shelf, or run `tableau_remove_parameter`. Update the tests the plan describes to match.
- In pr_info/steps/step_2.md (~line 52), decide whether an action use is changeable from where that action actually sits (workbook level or datasource level), not from whether any workbook-level action has the same caption. Add a test case where a datasource-level action and a workbook-level action share a caption, and check that the datasource-level use is still labelled not changeable.
- In pr_info/steps/step_3.md (~line 20), add a planned test that puts the field in every `describes` and `organised in` place listed in `_PLACES`/`_FORMATS`, runs `_remove_unused`, and checks that no reference to the field remains. This makes a place missing from `_CLEANUP` fail a test.
- In pr_info/steps/step_4.md (~line 46), fix the location of `run_tool`: it is defined in `tests/conftest.py`, not `tests/tools/conftest.py`.
- In pr_info/steps/step_8.md (~line 19), check `tests/sample_workbooks/demo.twbx` (its README or contents) to see whether it already has a Parameters datasource. Write down the result and plan the one PAR-05 setup path that fits it, instead of leaving the choice to the implementer.

**Changes**:

applied
applied
applied
applied
applied
applied
