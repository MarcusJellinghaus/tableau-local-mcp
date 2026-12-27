# review-plan review log 1

## Round 1 — 2026-12-27

**Findings**:

pr_info/steps/step_8.md:61 — high — When there are unsaved edits, the memory list keeps only findings of kind `package` from `read_package`. But step 1 (`step_1.md:98`) reports a `.twbx` that doesn't hold exactly one `.twb` as an `unreadable` finding. So once a package with two `.twb` files has edits, its problem is dropped, and `compare` counts it as "fixed by the edits". This breaks the constraint "the tool checks the package itself, not only the workbook in memory". Fix: give the one-`.twb` finding kind `package`, and parse the first `.twb` as the server does, so the disk tree is still checked.
pr_info/steps/step_1.md:87 — high — Tool tests (`test_sorts`, `test_workbook`, `test_calc_field_*`, `test_table_calc_formulas`) and `llm_test_run.check_files` are changed to assert `problems(check_file(path)) == []`. After step 3, schema findings become warnings when `source-build` is outside 2026.1–2026.3: the `0.0.0` fixtures do, and so may the 18.1 sample `demo.twbx`. Those tests would then stop catching schema damage that the server causes, without failing. Fix: where the sample gives no findings, assert `check_file(path) == []`; let only HYP-08-style cases filter to problems. Step 3 should read the sample's `source-build` and state the outcome, not leave it open (`step_3.md:63`).
pr_info/steps/step_1.md:111 — medium — `SAMPLE`, `DS`, `TABLE` and the XML snippets go into `tests/checks/conftest.py`. `tests/` has no `__init__.py`, so `from conftest import …` (the repo's existing pattern) loads `tests/conftest.py`, not the new file. Also, the `damage`/`damage_rich` fixtures there can't be seen from `tests/tools/test_workbook_check_tool.py`, which needs damaged and prepared workbooks (`step_8.md:75-85`). Fix: put the constants in a uniquely named helper module, and the fixtures where `tests/checks/` and `tests/tools/` can both reach them.
pr_info/steps/summary.md:81 — low — Test files don't mirror the source modules, as the knowledge-base layout rule asks: `test_check_fcp.py` tests `read.py`, `test_check_severity.py` tests `structure.py`, and `tests/tools/test_workbook_check_tool.py` tests `tools/workbook_check.py`. No `test_<module>.py` name collides with an existing one.

**Decisions**:

tasks

- In pr_info/steps/step_1.md (around line 98), give the finding for a .twbx that does not hold exactly one .twb the kind `package` instead of `unreadable`. When the package holds two or more .twb files, parse the first one the way the server does so its tree is still checked. Update pr_info/steps/step_8.md (around line 61) to match, so that with unsaved edits this finding stays in the in-memory list and `compare` does not count it as fixed by the edits.
- In pr_info/steps/step_1.md (around line 87), change the tool tests (test_sorts, test_workbook, test_calc_field_*, test_table_calc_formulas) and llm_test_run.check_files to assert `check_file(path) == []` wherever the sample gives no findings. Filter to `problems(...)` only for HYP-08-style cases that really produce warnings. In pr_info/steps/step_3.md (around line 63), name the `source-build` of the 0.0.0 fixtures and of the demo.twbx sample. State whether their schema findings become warnings and how the affected tests handle that, instead of leaving it open.
- In pr_info/steps/step_1.md (around line 111), move SAMPLE, DS, TABLE and the XML snippets out of tests/checks/conftest.py into a helper module with a unique name that tests can import directly. Place the `damage`/`damage_rich` fixtures where both tests/checks/ and tests/tools/ can see them (e.g. tests/conftest.py), so tests/tools/test_workbook_check_tool.py (step_8.md:75-85) can use them. Update the import references in the step files to match.

**Changes**:

applied
applied
applied
applied

## Round 2 — 2026-12-27

**Findings**:

pr_info/steps/step_1.md:87 — medium — `check_files` calls `package_changes(path, old)` whenever `old` exists. `package_changes` opens both zips, but nothing covers the case where the new file is broken. So the existing test in `tests/test_llm_test_run.py` (writes `b"broken"` to `new/demo.twbx`, then calls `check_files`) would get an uncaught `BadZipFile` instead of a line. Step 1 also says the reason text never includes the error type, while that test asserts `"BadZipFile" in check_files(new, old)[0]`, and the step lists the module only for import changes. Fix: make `package_changes` return `[]` when either archive can't be read, because `check_file` already reports it. Adapt that assertion to the new `can't read the file:` message.
pr_info/steps/step_8.md:84 — low — Decision 11 covers a file that was "changed or removed" on disk while edits are in memory. The TESTS item covers only "changed". Add the removed-file case: the memory is checked, the `NO_COMPARISON` note is shown, there is no `ToolFailure`, and the edits stay cached.

**Decisions**:

tasks

- In pr_info/steps/step_1.md (around line 87), make `package_changes(path, old)` return `[]` when either archive can't be read, because `check_file` already reports the unreadable file. List tests/test_llm_test_run.py as changed beyond imports: the test that writes `b"broken"` to new/demo.twbx and calls `check_files` must now assert the new `can't read the file:` message, not `"BadZipFile"`. That keeps it consistent with the rule that reason text never includes the error type.
- In pr_info/steps/step_8.md (around line 84), add a test for decision 11's removed-file case: the file is deleted from disk while edits are in memory. Assert that the in-memory workbook is checked, the `NO_COMPARISON` note is shown, no `ToolFailure` is raised, and the edits stay cached.

**Changes**:

applied
applied
applied

## Round 3 — 2026-12-27

**Findings**:

pr_info/steps/step_1.md:101 — medium — Today `test_prepared_workbook_is_valid` expects findings for the damaged cases DMG-01, DMG-02 and DMG-05, and compares each prepared file with `SAMPLE`. The plan says to assert `check_file(path) == []` for "every case except HYP-08". That contradicts the damaged cases, and it silently drops the `package_changes(path, SAMPLE)` comparison. State that the damaged cases must still give problems and that `package_changes(path, SAMPLE) == []` stays for every case except HYP-08.
pr_info/steps/step_5.md:62 — medium — The test "extract switched off → one warning for `demo.csv`; with an absolute `directory` → nothing" only works if the sample's textscan `directory` is relative or missing. Tableau usually writes an absolute directory, and the plan never states the sample's actual value. The step 1 HYP-08 special case (`step_1.md:102`) rests on the same assumption. Read the value from `demo.twb` and set the expected outcome from it.
pr_info/steps/step_8.md:49 — medium — `ToolFailure(f"Could not read '{given}': {reason}")` doesn't say how `reason` is built from an `OSError`. `str(OSError)` contains the resolved path, which breaks the constraint "Name paths as they were given". Reuse `workbook_io._unreadable(given, error)`, which uses `strerror`. Apply the same rule to the stderr line of the command (`step_9.md:48`).
pr_info/steps/step_4.md:24 — medium — Decision 3 asks for `groupfilter` levels in "filters", but the plan checks them only in worksheet filters ("pages and filter levels go into sheet_findings", line 33). Datasource filters (`datasources/datasource/filter//groupfilter[@level]`) are left out. If they were added under kind `filter`, they would get the worksheet hint `tableau_remove_worksheet_filter`, which is the wrong tool for them. Name the kind for datasource-filter levels (e.g. `datasource-filter`) and add one damaged-workbook test.

**Decisions**:

dismiss

**Changes**:

dismiss
