# review-plan review log 1

## Round 1 — 2026-12-30

**Findings**:

pr_info/steps/step_3.md:60 — medium — `given = model_fields_set - {...}` also counts inputs sent as an explicit `null`. A client that sends `"url": null` with `item_type: "text"` is then refused for a combination it never asked for. Count only fields whose value is not None, and use the same rule for the "no input at all" checks in steps 2 and 6.
pr_info/steps/step_1.md:77 — medium — TESTS miss two rules from issue §2: `datasource_name` that names another data source together with `measure_values` is refused, and the reply names the data source the tool picked when two data sources have a measure with the same name (`_datasource_note`).
pr_info/steps/summary.md:114 — medium — `TOOL_LIST_LIMIT` has only about 1,460 characters of headroom at d8a47c4. Steps 1–3 add long joined descriptions, such as the default-size list of `add_dashboard_item`, and no step before 19 may raise the limit. The plan should say what a step does when `test_mcp_client` fails on the limit, for example set it to the measured size plus 5 % in that step.
pr_info/steps/step_15.md:9 — medium — This one step makes 76 tool renames plus text edits across about 230 files in `src/`, `tests/` and `docs/`, and there is no bulk-replace tool. That is unlikely to fit one implement run. Split it, for example the 20 real renames first, then the 44 prefix-only renames together with the `test_server.py` prefix check.
pr_info/steps/step_16.md:16 — medium — Renaming `filepath` and `datasource_name` in about 180 files by hand with `edit_file` is too large for one step. Split it by area: `src/` and docs, then the tests in two halves.
pr_info/steps/step_15.md:56 — low — The exit grep ("only the package name may remain") contradicts step 19, which still changes `tableau_local` in the README and `tableau_query_hyper` in `docs/scope.md` (step_19.md:15). Either move those edits to step 15 or exempt them from the grep.
pr_info/steps/step_7.md:41 — low — Refusing old node words with a message that names the new word keeps old names in the code, which goes against decision 2 ("no old names, no transition"). A plain "unknown type, use: …" refusal is enough.
pr_info/steps/step_3.md:62 — low — The `worksheet` item finds its sheet with `_worksheet_named`, which ignores case, while `filter` and `legend` keep today's exact `.//worksheet` lookup. That gives one tool two lookup rules; use `_worksheet_named` for all three.
pr_info/steps/step_2.md:67 — low — Step 2 changes the labels of `modify_worksheet` (no longer destructive, now idempotent), but its TESTS don't name `tests/test_tool_labels.py`; step 6 does name it for the same kind of change.

**Decisions**:

tasks

- pr_info/steps/step_3.md:60 — change the 'given inputs' rule so it counts only fields whose value is not None (not every field in `model_fields_set`), so an explicit `null` is never treated as a sent input. Apply the same rule to the 'no input at all' checks in step_2.md and step_6.md, and add a test to each of those steps' TESTS: a field sent as explicit null next to a valid item_type is accepted.
- pr_info/steps/step_1.md:77 — add two tests to TESTS: (a) `datasource_name` naming a different data source together with `measure_values` is refused; (b) when two data sources hold a measure with the same name, the reply names the data source the tool picked (`_datasource_note`).
- pr_info/steps/summary.md:114 — add a rule for steps 1–18: if `test_mcp_client` fails on `TOOL_LIST_LIMIT` in a step, that step sets the limit to the measured size plus 5 % and says so in its commit message.
- pr_info/steps/step_15.md — split this step in two: first the ~20 real tool renames, then the ~44 prefix-only renames together with the `test_server.py` prefix check. Renumber the later step files and update the references to them in summary.md.
- pr_info/steps/step_16.md — split the `filepath`/`datasource_name` parameter rename by area: one step for `src/` and docs, then the tests in two halves (two steps). Renumber the later step files and update the references to them in summary.md.
- pr_info/steps/step_15.md:56 — resolve the conflict with step_19.md:15: either move the README `tableau_local` and `docs/scope.md` `tableau_query_hyper` edits into the rename step, or list them as exceptions in the exit grep.
- pr_info/steps/step_7.md:41 — drop the refusal message that maps old node words to new ones. Refuse unknown words with a plain 'unknown type, use: …' list, so the code keeps no old names (decision 2).
- pr_info/steps/step_2.md:67 — add `tests/test_tool_labels.py` to TESTS for the label changes on `modify_worksheet` (no longer destructive, now idempotent).

**Changes**:

applied
applied
applied
applied
applied
not applied: splitting by area leaves two broken steps. Once src/ uses file_path, every test still sending filepath= fails until the last test half lands, which breaks the one-commit-per-green-step rule. Splitting by tool-module group, with src/ and its tests together in each step, keeps every step green; reported below as step_17.md:16.
applied
applied
applied

## Round 2 — 2026-12-30

**Findings**:

pr_info/steps/step_1.md:58 — medium — The summary (rule 3) says every joined tool decides "nothing to change" at the end by comparing the workbook hash and then replies `No change`. Step 1's ALGORITHM leaves this out for `modify_shelves`, for example `rows` set to the shelf's current fields, and TESTS has no "same call twice → `No change`, workbook hash unchanged" case. Steps 2 and 6 both have it.
pr_info/steps/step_17.md:16 — medium — Carried over from round 1 and still open: one step renames `filepath`/`datasource_name` in about 180 files with `edit_file`, and every `replace_all` call returns its diff, so the run may outgrow its context. Split it by tool-module group, each step changing the `src/` models together with their tests, so every step stays green.
pr_info/steps/step_18.md:32 — low — "`add_parameter` … already use the names on the right; check that `modify_*` now match them exactly" is false for `values`. `add_parameter` keeps `allowed_values` until step 19 (step_19.md:27), so the check fails in step 18. Either move `add_parameter`'s `allowed_values` → `values` into step 18, or leave `values` out of the check.

**Decisions**:

tasks

- pr_info/steps/step_1.md:58 — add the final 'nothing to change' check to the ALGORITHM for `modify_shelves`: compare the workbook hash and reply `No change` when it did not change, for example when `rows` is set to the shelf's current fields. Add a TESTS case: the same call twice → the second call replies `No change` and the workbook hash stays the same.
- pr_info/steps/step_17.md:16 — split the `filepath`/`datasource_name` parameter rename into several steps by tool-module group. Each step changes the `src/` models of its group together with their tests and docs, so every step stays green. Renumber the later step files and update the references to them in summary.md.
- pr_info/steps/step_18.md:32 — move `add_parameter`'s `allowed_values` → `values` rename from step_19.md:27 into step 18, so the exact-match check against `modify_*` holds in step 18. Remove it from step 19.

**Changes**:

applied
applied
applied
applied

## Round 3 — 2026-12-30

**Findings**:

pr_info/steps/step_1.md:32 — high — Step 1 adds `_dashboard_named`, but nothing calls it until step 3 and step 1's tests cover only `_worksheet_named`. That leaves an unused, untested function in step 1, and vulture (60 % confidence, run on `src` and `tests`) will flag it, so step 1 fails its own "every check passes" exit. Fix: move `_dashboard_named` and its tests (exact match wins, then case-insensitive, refusal lists the dashboards) to step 3, its first user. Or keep it in step 1 and add those tests to step 1's TESTS.
pr_info/steps/step_2.md:12 — medium — The old `tableau_modify_worksheet` moves to `worksheets_manage.py`, but it uses `_worksheet_table`, which stays in `worksheet_shelves.py` for `modify_shelves`. Tool modules can't import each other (`tools-independent` contract). WHERE should say how the joined tool finds the sheet's `<table>`, e.g. `_worksheet_named(...)` then `ws.find(".//table")`, or `_worksheet_table` moved into a core module.

**Decisions**:

tasks

- pr_info/steps/step_1.md:32 — move `_dashboard_named` out of step 1 and into step 3, where it is first called. Move its tests into step 3's TESTS as well: exact match wins, then a case-insensitive match, and the refusal lists the dashboards. Step 1 then leaves no unused function for vulture to flag.

**Changes**:

applied
applied

## Round 4 — 2026-12-30

**Findings**:

`pr_info/steps/step_11.md:47` — high — The test example doesn't match its step. It uses `remove_reference_line` with `refline_id` as an unknown input that must be refused, but `refline_id` is still that tool's real input name in step 11. Step 20 renames it to `reference_line_id`, so in step 11 the input is accepted and the test fails. Fix: in step 11, use input names that no tool has. The check that old names are refused belongs to step 20, which already plans one such case per renamed input. Line 7 uses the same wrong example.

**Decisions**:

tasks

- pr_info/steps/step_11.md:47 and :7 — swap the unknown-input example for an input name that no tool has, in place of `refline_id` on `remove_reference_line`. `refline_id` is still a real input of that tool until step 20, so the step 11 test would fail. Step 20 keeps the checks that old input names are refused.

**Changes**:

applied
applied

## Round 5 — 2026-12-30

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
