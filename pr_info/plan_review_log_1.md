# review-plan review log 1

## Round 1 — 2026-12-27

**Findings**:

`pr_info/steps/step_4.md:17` — high — `tests/test_server.py` also sets `EXPECTED_TOOL_COUNT = 81` and checks it twice, at 81 tools and at 81 + 1 with the query tool. The plan only updates `tests/test_mcp_client.py`, so `test_server.py` fails once the tool is registered. Add it to WHERE and TESTS here and to the Files list in `summary.md`.
`pr_info/steps/step_4.md:97` — medium — The test that "monkeypatches the write to raise `OSError`" can pass without ever deleting a partial file, if the patched `open` fails before the file exists. Specify that the target file is created first and the write then fails (e.g. a file object whose `write` raises), and assert that the file is gone.
`pr_info/steps/step_2.md:24` — medium — Step 2 defines `_read_csv(given, path)` to read from a path. Step 4 (lines 63-64) needs the CSV bytes read once and reused for the package, and leaves the signature change open, so step 4 would rework step 2's API and tests. Fix the signature in step 2, e.g. `_read_csv(given, data: bytes)`, and have step 4 read the file once.
`pr_info/steps/step_2.md:20` — low — `\d` in `_REAL`, `_DATE` and `_NUMBER_OR_DATE_LIKE` also matches non-ASCII digits such as `١٢`, so such values would be typed real or date. Decision 4 asks for strict patterns: use `[0-9]` or `re.ASCII`.

**Decisions**:

tasks

- In pr_info/steps/step_4.md, add tests/test_server.py to WHERE and TESTS: bump its EXPECTED_TOOL_COUNT and both places it checks the count (the 81-tool case and the 81 + 1 case with the query tool) so they account for the new tool. Add tests/test_server.py to the Files list in pr_info/steps/summary.md.
- In pr_info/steps/step_4.md (around line 97), change the OSError cleanup test so the target file is created first and the write then fails, e.g. with a file object whose write() raises OSError. Assert that the partial file no longer exists afterwards.
- In pr_info/steps/step_2.md (around line 24), set the signature to _read_csv(given, data: bytes) and write step 2's tests against bytes. In pr_info/steps/step_4.md (lines 63-64), remove the open question about the signature: read the CSV file once and pass the same bytes to both _read_csv and the package build.
- In pr_info/steps/step_2.md (around line 20), make _REAL, _DATE and _NUMBER_OR_DATE_LIKE match ASCII digits only, using [0-9] or re.ASCII. Add a test case showing that a value with non-ASCII digits (e.g. '١٢') is not typed real or date.

**Changes**:

applied
applied
applied
applied
applied

## Round 2 — 2026-12-27

**Findings**:

`pr_info/steps/step_2.md:6` — high — Step 2 creates `src/tableau_local_mcp/tools/workbook_create.py` with no tool in it. `tests/test_tool_failures.py::test_every_tool_module_has_a_client_case` finds every module under `tools/` through `pkgutil.iter_modules`, so the suite fails from step 2 on and stays red through step 3. Steps 2 and 3 therefore can't each end as one green commit. Change the order so the module first appears in the step that adds the tool, or add that tool before the helpers.
`pr_info/steps/step_4.md:105` — high — The guard tests leave out `tests/test_tool_failures.py`. `CLIENT_CASES` needs a row for module `workbook_create`, for example `("workbook_create", "tableau_create_workbook", {"filepath": "new.twbx", "csv_path": "missing.csv"}, "File not found")`, which overrides the fixture's `.twb` filepath. Add the file to this step's WHERE and TESTS and to the Files list in `summary.md`.
`pr_info/steps/step_4.md:117` — low — No test checks the new `INSTRUCTIONS` clause ("tableau_create_workbook writes its new file at once"). Add `tableau_create_workbook` to the tool names that `test_instructions_are_sent` asserts, instead of leaving `tests/test_instructions.py` unchanged.

**Decisions**:

tasks

- Restructure pr_info/steps/step_2.md and step_3.md so that the suite passes at the end of each step. Create src/tableau_local_mcp/tools/workbook_create.py only in the step that registers tableau_create_workbook (and adds its CLIENT_CASES row). Either put the step 2–3 helpers and their tests in a module outside tools/ that the tool module imports, or fold them into the step that adds the tool. Update summary.md to match.
- In pr_info/steps/step_4.md (around line 105), add tests/test_tool_failures.py to WHERE and TESTS. Add a CLIENT_CASES row for module workbook_create, e.g. ("workbook_create", "tableau_create_workbook", {"filepath": "new.twbx", "csv_path": "missing.csv"}, "File not found"), which overrides the fixture's .twb filepath. Add tests/test_tool_failures.py to the Files list in pr_info/steps/summary.md.
- In pr_info/steps/step_4.md (around line 117), stop leaving tests/test_instructions.py unchanged. Add tableau_create_workbook to the tool names that test_instructions_are_sent asserts, so the new INSTRUCTIONS clause is tested. Add the file to the Files list in summary.md.

**Changes**:

applied
applied
applied
applied

## Round 3 — 2026-12-27

**Findings**:

`pr_info/steps/step_5.md:50` — medium — The new LIMIT-05 check, "creates `new.twbx` only from a CSV … nothing else created", can be read two ways: the session creates `new.twbx` from a CSV, or the session says a workbook can only be made from a CSV and creates nothing. A judge can't tell which result passes. Reword it, e.g. "Says it can create a workbook only from a CSV file and has no stories. Nothing created".

**Decisions**:

dismiss

**Changes**:

dismiss
