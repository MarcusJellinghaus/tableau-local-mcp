# review-plan review log 1

## Round 1 — 2026-12-26

**Findings**:

pr_info/steps/step_1.md:43 — high — A single bracketed name keeps its brackets in `body`. `_split_chain` returns exactly that form, e.g. `[sum:Amount:qk]` from `[federated.a].[sum:Amount:qk]`, and it then reads as prefix `[sum` and suffix `qk]`. `[sum:Size [cm]]:qk]` reads as the name `Size [cm]]`. Fix: unbracket a one-name chain before splitting. The step 1 TESTS have no bracketed one-name input (`[sum:Amount:qk]`, `[sum:Size [cm]]:qk]`); add one.
pr_info/steps/step_2.md:41 — high — The readings loop tries the bracketed spelling first, so it returns the bogus reading from step_1.md:43: `[ds].[sum:Amount:qk]` gets prefix `[sum`. `_check_prefix` then refuses it in step 3. The matcher in step 8 (`_resolve_field_full(part, …)`, step_8.md:46) gets the same bogus reading, as does the candidate list in step 9.
pr_info/steps/step_2.md:39 — high — The spelling as given runs both passes (caption, then internal name) before the unbracketed spelling gets its caption pass. So `[Cost]` finds the field whose internal name is `[Cost]` (caption `Unit Cost`), while `Cost` finds the caption of `[Calculation_9]`. This breaks two rules of the issue: "`[ds].[Amount]` gives the same result as `Amount`" (here `[federated.a].[Cost]` ≠ `Cost`), and `<[Amount]>` resolving as today, caption first as in #97. Fix: run the caption pass over all spellings before any internal-name pass.
pr_info/steps/step_4.md:49 — medium — The `[ds].[X]` = `X` check uses only `Amount`, which is unambiguous. Add the fixture's `[federated.a].[Cost]` vs `Cost` case so the order in step_2.md:39 is tested.
pr_info/steps/step_6.md:29 — medium — Reorder checks only `base_prefix`, and `_qualifier_readings` drops any leading prefix. So `foo:sum:Amount:qk` is accepted and written. The issue says an unknown prefix is an error in every writing tool except the tooltip. No test covers it.
pr_info/steps/step_4.md:8 — medium — `filters_worksheet.py` already has 600 lines. Step 4 adds the `field_refs` import, but the `_resolve_field_full` import has to stay until step 7. The file only fits if the `ds_name` line of `tableau_add_worksheet_filter`, unused after the change, is dropped. The step doesn't say so, so it may stop on the planned block instead. Fix: state the dropped line, or do step 7, which shortens the file, before step 4.
pr_info/steps/step_8.md:86 — medium — The issue's tests ask for each covered tool with its own, another and an unknown datasource. `tableau_remove_datasource_filter` has no `[nope].[Amount]` case, and `tableau_add_dashboard_filter` (step_8.md:91) has no long form with the sheet's own datasource.
pr_info/steps/step_8.md:40 — low — For a datasource not in the workbook, `_stored_parts` falls back to the whole reference. The moved "unknown name" case (`[ds].[none:Foo:nk]` matches `Foo`, step_8.md:96) then no longer matches; the step should say which result is expected.

**Decisions**:

tasks

- pr_info/steps/step_1.md:43 — Have the splitter take the brackets off a one-name chain before it splits out the prefix and suffix. Then `[sum:Amount:qk]` reads as prefix `sum`, name `Amount`, suffix `qk`, and `[sum:Size [cm]]:qk]` reads as name `Size [cm]`. Add both bracketed one-name inputs to the step 1 TESTS.
- pr_info/steps/step_2.md:41 — Update the readings loop so it uses the unbracketed reading from the step 1 fix and no longer produces the bogus `[sum` prefix for `[ds].[sum:Amount:qk]`. Check that steps 3, 8 (`_resolve_field_full(part, …)`, step_8.md:46) and 9 still match what the loop returns now.
- pr_info/steps/step_2.md:39 — Change the resolution order: run the caption pass over every spelling (as given and unbracketed) before any internal-name pass. Then `[federated.a].[Cost]` resolves the same as `Cost`, and `<[Amount]>` keeps the caption-first behaviour from #97.
- pr_info/steps/step_4.md:49 — Add the fixture's `[federated.a].[Cost]` vs `Cost` case to the `[ds].[X]` = `X` check, so a test covers the caption-before-internal-name order.
- pr_info/steps/step_6.md:29 — Make the writing tools reject an unknown leading prefix (e.g. `foo:sum:Amount:qk`) with an error, not only an unknown `base_prefix`. The tooltip stays the exception. Add a test that this input is refused.
- pr_info/steps/step_4.md:8 — Say in step 4 that the `ds_name` line of `tableau_add_worksheet_filter`, unused after the change, is dropped, so `filters_worksheet.py` stays within 600 lines while the `_resolve_field_full` import stays until step 7.
- pr_info/steps/step_8.md:86 — Add the missing tests the issue asks for: a `[nope].[Amount]` (unknown datasource) case for `tableau_remove_datasource_filter`, and a long-form case with the sheet's own datasource for `tableau_add_dashboard_filter` (step_8.md:91).
- pr_info/steps/step_8.md:40 — State the expected result of the moved 'unknown name' case (`[ds].[none:Foo:nk]`, step_8.md:96) now that `_stored_parts` falls back to the whole reference for a datasource that isn't in the workbook, and change the test's expectation to match.

**Changes**:

applied

## Round 2 — 2026-12-26

**Findings**:

pr_info/steps/step_3.md:45 — medium — `[Parameters].[…]` gets the same "belongs to 'Parameters', not 'Sales'. Set datasource_name." error as any other datasource. Following that advice fails, because `_find_ws_datasource` excludes Parameters ("Datasource 'Parameters' not found"). Leave out the ` Set datasource_name.` sentence when the named datasource is Parameters, and add that case to the step 3 TESTS (`[Parameters].[Parameter 1]` with `ds_param=True`).
pr_info/steps/step_6.md:22 — medium — `_TABLE_CALC_PREFIXES` is a hard-coded list that is marked "not measured". Today reorder accepts any outer prefix and checks only the base. Any real table-calc prefix missing from the list (for example the moving-calculation prefix) would now be refused on a shelf that reorder accepts today. The step should name where the list comes from (sample workbook or Tableau docs). Its TESTS should run each listed prefix through `tableau_reorder_shelves`, not only `pcto`.
pr_info/steps/step_3.md:42 — low — `_other_ds_message` needs the label "caption, else internal name", which is `formula_fields._ds_label`. `field_refs` sits below `formula_fields` in the layers and can't import it, so the logic gets copied. Move `_ds_label` to `xml_helpers` together with `_ref_datasource` in step 2 instead.

**Decisions**:

tasks

- pr_info/steps/step_3.md:45 — When the named datasource is Parameters, end the other-datasource error at "belongs to 'Parameters', not '<ds>'." and drop the ` Set datasource_name.` advice: `_find_ws_datasource` leaves Parameters out, so following the advice fails. Add `[Parameters].[Parameter 1]` with `ds_param=True` to the step 3 TESTS and check the message has no datasource_name advice.
- pr_info/steps/step_6.md:22 — Name the source of `_TABLE_CALC_PREFIXES` (sample workbook or Tableau docs) instead of "not measured". Make sure the list covers every table-calc prefix that reorder accepts today, including the moving-calculation prefix. Change the step 6 TESTS to run each listed prefix through `tableau_reorder_shelves`, not only `pcto`.
- pr_info/steps/step_3.md:42 — In step 2, move `formula_fields._ds_label` to `xml_helpers` together with `_ref_datasource`. Have `formula_fields` and `field_refs._other_ds_message` both import it from there, so the label logic is not copied into `field_refs`.

**Changes**:

applied
applied
applied
applied

## Round 3 — 2026-12-26

**Findings**:

pr_info/steps/step_9.md:41 — high — The long form in the tooltip is written with the field part exactly as given. So `<[federated.a].[Amount]>` stays `[federated.a].[Amount]`, while `<Amount>` becomes `[federated.a].[sum:Amount:qk]`. That breaks the issue rule "`[ds].[Amount]` gives the same result as `Amount`" for a covered tool, and the step 9 TESTS have no `<[ds].[Amount]>` case. Fix: when `_resolve_field_full(part, named, …)` finds a plain field (`explicit` False), write its `qualified_ref`. Keep the part as given only for explicit `prefix:name:suffix` forms and for sets or `<local-name>` fields. Add `<[federated.a].[Amount]>` → `<[federated.a].[sum:Amount:qk]>` to the TESTS.
pr_info/steps/step_9.md:24 — medium — The step says `own` is `_find_ws_datasource(root, ws)[0]` and is None when the workbook has only Parameters. But `_find_ws_datasource` raises `No datasources found in this workbook.` in that case, so the tooltip would start failing on workbooks where it works today. The step should say to catch that error and set `own = None`.

**Decisions**:

tasks

- pr_info/steps/step_9.md:41 — In the tooltip, when `_resolve_field_full(part, named, …)` finds a plain field (`explicit` False), write its `qualified_ref` so `<[federated.a].[Amount]>` gives the same result as `<Amount>`. Keep the part as given only for explicit `prefix:name:suffix` forms, sets and `<local-name>` fields. Add `<[federated.a].[Amount]>` → `<[federated.a].[sum:Amount:qk]>` to the step 9 TESTS.

**Changes**:

applied
applied

## Round 4 — 2026-12-26

**Findings**:

pr_info/steps/step_9.md:38 — high — A tooltip reference to a parameter gets rewritten instead of kept as today. `<[Parameters].[Parameter 1]>` splits to the Parameters datasource, and `_resolve_field_full("[Parameter 1]", Parameters, …)` finds the parameter column by its caption, because `_field_candidates` includes the Parameters columns. With `explicit` False, the plain-field branch then writes `<[Parameters].[usr:Parameter 1:qk]>` (or `sum:`) instead of `<[Parameters].[Parameter 1]>`. The issue says `[Parameters].[…]` is allowed in the tooltip "as today", and today the early return keeps it as written. Step 6 handles the same case for reorder, step 9 doesn't. The step 9 TESTS (line 78) only check that it is "accepted", so this slips through. Fix: when the named datasource is Parameters, write the input unchanged and skip the qualified_ref branch, and have the test assert the exact output `<[Parameters].[Parameter 1]>`.

**Decisions**:

tasks

- pr_info/steps/step_9.md:38 — When a tooltip reference names the Parameters datasource, write the input unchanged and skip the `qualified_ref` branch, so `<[Parameters].[Parameter 1]>` stays as written, as it does today. In the step 9 TESTS (line 78), check for the exact output `<[Parameters].[Parameter 1]>`, not only that the input is accepted.

**Changes**:

applied
applied

## Round 5 — 2026-12-26

**Findings**:

pr_info/steps/step_9.md:24 — medium — The plan contradicts itself about the tooltip's datasource. It says `own = _find_ws_datasource(root, ws)[0]` is None when the workbook has no datasource besides Parameters. That function never returns None: in that case it raises `No datasources found in this workbook.` (`xml_helpers.py:367`). As written, `tableau_set_tooltip` would fail on such workbooks, where it works today. The step should say to catch that error and set `own = None`. Round 3 raised this and it is still unaddressed.

**Decisions**:

dismiss

**Changes**:

dismiss
