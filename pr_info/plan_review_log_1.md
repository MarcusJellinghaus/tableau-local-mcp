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

## Round 2 — 2026-12-27

**Findings**:

pr_info/steps/step_2.md:56 — high — The refusal will treat story-point values as uses, which the issue's "Leave" decision forbids. The search walks `<currentDeltas>` / `<capturedDeltas>`, so a story point's saved `<datasource name='Parameters'><column name='[Parameters].[Parameter 1]' value='10'/>` comes back as a direct `story` / `other: column` use with role `use` (analytical: read from `_Scanner.walk`, `_owner` and `_read`, not probed). The plan counts every story place as a refusal, so a parameter or field used only in story-point values is refused instead of removed. `_Use` holds no element, so `field_removal` can't filter these out. Step 1 needs a small `field_uses` change that leaves deltas out of the uses, or the plan must record another way to handle them.
pr_info/steps/step_2.md:113 — high — No test covers "used only in values stored per story point: not refused, removed". Step 3:91 checks only that the clean-up leaves those values alone, not the refusal. Add the case to step 2's TESTS, with the parameter form from `tests/tools/test_parameters.py` `_STORY`, and an end-to-end case to step 5's TESTS.
pr_info/steps/step_8.md:23 — medium — `_edit` runs `xml.replace(old, new)` on every match. A replacement on `<datasources>` therefore also inserts the Parameters datasource into each sheet's `<view><datasources>`, which `_sheet_datasource` shows exists in every sheet. Anchor the replacement on the first top-level datasource's opening tag (`<datasources>` followed by the `federated.07fu…` datasource), or use `_rewrite` with a single replacement.
pr_info/steps/step_2.md:42 — low — The `datasource` row lists only `filter`. A datasource filter with a condition or a Top N gets the place `condition` / `Top N` (`_attr_place` sets them for any kind). The error would then wrongly say "no tool can change it", although `tableau_remove_datasource_filter` removes the filter. Add `(datasource, condition)` and `(datasource, Top N)` to `_CHANGEABLE`.

**Decisions**:

tasks

- In pr_info/steps/step_2.md (~line 56) and step 1, keep story-point values out of the refusal. Story points save values like `<datasource name='Parameters'><column name='[Parameters].[Parameter 1]' value='10'/>` inside `<currentDeltas>`/`<capturedDeltas>`, and the search currently reports these as story uses. Plan a small step 1 change to `field_uses`: give uses found inside `<currentDeltas>`/`<capturedDeltas>` their own place, e.g. `story point value`, so they no longer appear as `story`/`other: column`. Then make step 2 leave that place out of the refusal, as the issue's 'Leave' decision requires. Record in the plan that `field_uses` output shows these with the new place.
- In pr_info/steps/step_2.md TESTS (~line 113), add the case 'a parameter used only in values stored per story point is not refused and is removed', built from the parameter form in `_STORY` in `tests/tools/test_parameters.py`. Add a matching end-to-end case to step 5's TESTS.
- In pr_info/steps/step_8.md (~line 23), fix the PAR-05 setup edit. A plain `xml.replace` on `<datasources>` also inserts the Parameters datasource into every sheet's `<view><datasources>`. Anchor the replacement on the first top-level datasource's opening tag (`<datasources>` followed by the `federated.` datasource), or use `_rewrite` with a single replacement.
- In pr_info/steps/step_2.md (~line 42), add `(datasource, condition)` and `(datasource, Top N)` to `_CHANGEABLE`. These are datasource filters, which `tableau_remove_datasource_filter` can remove, so the error must not say that no tool can change them. Add them to the step's test cases.

**Changes**:

applied
applied
applied
applied
applied

## Round 3 — 2026-12-27

**Findings**:

pr_info/steps/step_3.md:37 — high — The claim that "one rule gives the set/field split" holds only for column instances. Folder items, hierarchy fields and default sorts store the bare name (e.g. `[Name]`). `_resolve_chain` gives a bare name the owner `both`, and `_accepted_owners` accepts `both` for a set even when a field shares its name. So when `tableau_remove_set` removes a set named like a field, it also deletes that field's folder, hierarchy and default-sort entries. That breaks the issue's rule that the clean-up touches nothing else. Fix: when a field shares the name, a set removes only `set`-owner hits (its `InOut` instances), not `both` hits. Add this case to the step 3 test at line 89 (the field sits in a folder and has a default sort) and to the step 7 test at line 52.

**Decisions**:

tasks

- In pr_info/steps/step_3.md (~line 37), fix the set/field split for bare-name references. Folder items, hierarchy fields and default sorts store the bare name (e.g. `[Name]`), so they resolve to owner `both`. When `tableau_remove_set` removes a set and a field shares its name, remove only hits whose owner is `set` (the set's `InOut` instances) and skip `both` hits. The field's folder, hierarchy and default-sort entries must stay. Change the claim that 'one rule gives the set/field split' so it covers bare names. In the step 3 test (~line 89), put the same-named field in a folder and give it a default sort, then check both survive. Add the same case to the step 7 test (~line 52).

**Changes**:

applied
applied

## Round 4 — 2026-12-27

**Findings**:

pr_info/steps/step_1.md:69 — medium — The step 1 test expects `("use", "story", "Story", "story point value")`, but `_STORY` in `tests/tools/test_parameters.py` is written as `<dashboard name='Story' type-v2='storyboard'>`. `_Scanner._owner` treats a dashboard as a story only when `type='storyboard'`, so this fixture's use comes out with kind `dashboard`. Build the case on the places workbook's own `_STORY` (which uses `type='storyboard'`, name `Story 1`) and expect that name, or expect kind `dashboard`.
pr_info/steps/step_1.md:26 — medium — The `_attr_place` override and the "filter with a condition in a story point" test may cover something the scan never reaches. `_Scanner.walk` skips every `<worksheet>` that isn't a direct child of `<worksheets>`, and a story point's saved filters normally sit inside `<currentDeltas><worksheet>`. Find out where a delta filter can sit outside a nested worksheet. If it can't, drop the override and the filter case; if it can, name that layout in the test.
pr_info/steps/step_3.md:45 — medium — The `own` rule picks the nearest datasource ancestor, else the sheet's main datasource. For a `<column-instance>` inside a sheet's `<datasource-dependencies datasource='Parameters'>` (or a blended datasource), the sheet's main datasource is the wrong one: `_instance_columns` keys instances by the `datasource-dependencies` datasource, so `[none:Parameter 1:qk]` doesn't resolve and the parameter's instances stay behind. State that an instance resolves against the datasource of its `<datasource-dependencies>`. Add an assertion that a parameter's instances in a sheet are gone, at step 3 line 94 and step 5 line 47.

**Decisions**:

dismiss

**Changes**:

dismiss
