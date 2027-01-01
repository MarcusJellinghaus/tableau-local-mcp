# review-plan review log 1

## Round 1 — 2027-01-01

**Findings**:

pr_info/steps/step_1.md:27 — high — Changing the `describe_workbook` docstring breaks `tests/description_snapshot.json` (checked by `tests/test_tool_snapshot.py`), but step 1 lists no snapshot update in WHERE or TESTS (nor does `summary.md` tie it to step 1), so the step cannot end green; add regeneration with `UPDATE_TOOL_SNAPSHOT=1`.
pr_info/steps/step_2.md:44 — high — `_local` strips only the `_.fcp.X.true...` prefix, but Tableau also writes `_.fcp.X.false...` names, so a `false`-prefixed `connection` or attribute would skip hiding and leak secrets; strip both prefixes and test a `false`-prefixed secret (line 119).
pr_info/steps/step_2.md:101 — medium — The planned notice says an over-long line is "cut in the middle", but `bound_text` keeps the first 4,000 characters and drops the end, so the reply should say the rest of the line is cut off.

**Decisions**:

tasks

- In pr_info/steps/step_1.md (around line 27), add regeneration of `tests/description_snapshot.json` to step 1's WHERE and TESTS, because changing the `describe_workbook` docstring breaks `tests/test_tool_snapshot.py`. Regenerate it with `UPDATE_TOOL_SNAPSHOT=1`, and update pr_info/steps/summary.md so it ties this snapshot update to step 1.
- In pr_info/steps/step_2.md (around line 44), specify that `_local` strips both the `_.fcp.X.true...` and `_.fcp.X.false...` prefixes, so a `false`-prefixed `connection` element or attribute is still hidden. Add a test case with a `false`-prefixed secret to the step's tests (around line 119).
- In pr_info/steps/step_2.md (around line 101), reword the planned over-long-line notice: `bound_text` keeps the first 4,000 characters and drops the end, so the reply must say the rest of the line is cut off, not that it is "cut in the middle".

**Changes**:

applied
applied
applied
applied

## Round 2 — 2027-01-01

**Findings**:

pr_info/steps/step_2.md:86 — high — `read_xml` refuses a call without a part before `_parse_workbook`, but `tests/test_project_dir.py` calls every `file_path` tool with only `EXTRA_ARGS` and expects the path or file-type refusal, so its outside-path and `.csv` tests fail and step 2 cannot end green; add `"read_xml": {"worksheet_name": "Sheet 1"}` to `EXTRA_ARGS` and list that file in step 2's TESTS and `summary.md`, or check the path before the input refusal.

**Decisions**:

tasks

- In pr_info/steps/step_2.md (around line 86), add `"read_xml": {"worksheet_name": "Sheet 1"}` to `EXTRA_ARGS` in `tests/test_project_dir.py`, and list that file in step 2's WHERE and TESTS. Without it the outside-path and `.csv` tests fail, because `read_xml` refuses a call without a part before `_parse_workbook`. Add the file to pr_info/steps/summary.md under step 2.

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
