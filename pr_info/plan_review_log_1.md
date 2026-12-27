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
