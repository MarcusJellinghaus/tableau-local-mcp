# review-plan review log 1

## Round 1 — 2026-12-26

**Findings**:

pr_info/steps/step_3.md:55 — high — Step 3 converts `tools/workbook.py`, but `_find_datasource` (called at `tools/workbook.py` lines 186, 320 and 475) keeps raising `ValueError` until step 4. Once step 3 removes the `except ValueError`/`except Exception` handlers, these errors escape as plain `ValueError`: unknown datasource, several datasources, no datasources. The routine's `pytest.raises(ToolFailure)` checks then fail, and the step 3 client row (`tableau_set_datasource_caption`, "Nope") passes only because FastMCP wraps any exception. Fix: convert `_find_datasource`/`xml_helpers` before `tools/workbook.py`, either by swapping steps 3 and 4 or by moving the `tools/workbook.py` conversion after step 4.
pr_info/steps/step_2.md:54 — medium — Says the transitional `Error` alternative in `test_failed_calls.py` "goes in step 13". The summary and step_14.md:17 remove it in step 14, and step 13 is annotations/analysis_visuals.
pr_info/steps/step_8.md:25 — high — The list of failures worded differently leaves out `worksheets_create.py:143` "Datasource not found. Available: …". It doesn't start with `Error`, so the scan misses it, and the issue requires an explicit test for it.
pr_info/steps/step_10.md:19 — high — Leaves out `parameters.py:379` and `:480` "Parameter '…' not found. Available: …" (remove and modify parameter). These are not-found failures without an `Error` prefix, so the scan can't find them. They need a raise and an explicit test.
pr_info/steps/step_11.md:21 — high — Leaves out `filters.py:172` "Worksheet '…' not found. Available: …" and `filters_worksheet.py:225` "Datasource not found. Available: …". Neither starts with `Error`; both need a raise and explicit tests.
pr_info/steps/step_12.md:20 — high — Leaves out `tooltips.py:221` "Worksheet '…' not found.\n\n…" and `tooltips.py:355` "Worksheet '…' not found. Available: …". Neither starts with `Error`, so the scan misses both; they need a raise and explicit tests.

**Decisions**:

tasks

- Reorder the plan so `_find_datasource`/`xml_helpers` raise `ToolFailure` before `tools/workbook.py` loses its `except ValueError`/`except Exception` handlers: swap steps 3 and 4, or move the `tools/workbook.py` conversion after the xml_helpers step. Update the summary and step cross-references to match.
- Fix pr_info/steps/step_2.md:54: the transitional `Error` alternative in `test_failed_calls.py` is removed in step 14, not step 13. Make it match the summary and step_14.md.
- In pr_info/steps/step_8.md, add `worksheets_create.py:143` "Datasource not found. Available: …" to the failures that need a raise and an explicit test, because the `Error`-prefix scan does not find it.
- In pr_info/steps/step_10.md, add `parameters.py:379` and `parameters.py:480` "Parameter '…' not found. Available: …" (remove and modify parameter) to the failures that need a raise and explicit tests.
- In pr_info/steps/step_11.md, add `filters.py:172` "Worksheet '…' not found. Available: …" and `filters_worksheet.py:225` "Datasource not found. Available: …" to the failures that need a raise and explicit tests.
- In pr_info/steps/step_12.md, add `tooltips.py:221` "Worksheet '…' not found.\n\n…" and `tooltips.py:355` "Worksheet '…' not found. Available: …" to the failures that need a raise and explicit tests.

**Changes**:

applied
applied
applied
applied
applied
applied
applied

## Round 2 — 2026-12-26

**Findings**:

pr_info/steps/summary.md:82 — high — The transitional plan only covers `tests/test_failed_calls.py` (the `_outcome` helper added in step 2). Three other test sets run tools from several modules in one test and assert `reply.startswith("Error")`, so each module step from 4 to 13 breaks some of their rows: `tests/test_project_dir.py:199` (`test_all_tools_with_a_filepath_refuse_outside_paths`, every tool), `tests/test_xml_helpers.py:251` (`test_name_only_a_copy_uses_is_an_error_and_changes_nothing`) and `tests/test_name_lookups.py:89/107/127` (dashboards, dashboard_tree, annotations). No step names them. Fix: in step 2, give them the same "raised `ToolFailure` or `Error` reply" outcome as `test_failed_calls.py`, and finish them in step 14.
pr_info/steps/step_4.md:103 — high — The TESTS item says "`tests/test_project_dir.py`: refused paths → `pytest.raises(ToolFailure)`". But `test_refusals` is parametrized with `_list_fields`, `_save` and `_query`, and `_query` is `tableau_query_hyper`, which keeps returning text until step 5. A blanket switch fails the query rows in step 4. Only the list_fields and save rows (and `test_no_project_folder`) can change here.
pr_info/steps/step_5.md:14 — high — The WHERE/TESTS lists leave out `tests/test_project_dir.py`. Step 5 makes `_resolve_hyper_path` return a tuple, and `test_resolve_hyper_path_keeps_crafted_entry_inside` (`tests/test_project_dir.py:250`) uses the result as a path, so that test breaks. The `_query` rows of `test_refusals` also start raising in this step and must move to `pytest.raises(ToolFailure)`.
pr_info/steps/step_4.md:16 — medium — `tests/test_server.py` is not listed, yet step 4 converts the tools it calls. Its failure checks on `tableau_save_workbook` and `tableau_list_fields` (lines 166, 191, 204, 213, 224: `startswith("Error")` / `"Error" in result`) fail once those tools raise.
pr_info/steps/step_8.md:14 — medium — `tests/test_round_trips.py:132` (`test_create_worksheet_unknown_measure_filter`, `result.startswith("Error: Could not resolve fields:")`) calls `tableau_create_worksheet`, which step 8 converts. The file is not listed in WHERE/TESTS.
pr_info/steps/step_4.md:46 — medium — Save converts only `OSError`. In the save path, `_read_twb_bytes` (workbook_io.py:250) and `_write_twbx` (via `_twb_entry_name`, workbook_io.py:181) now raise `zipfile.BadZipFile`, and zip reads can raise `zlib.error`, for a `.twbx` damaged on disk after it was read. Those errors reach the client as unexpected exceptions with raw text; today the missing-`.twb` case is a `ValueError` reply. Fix: also catch `_UNREADABLE` around the source read and convert it with `_unreadable`.

**Decisions**:

tasks

- In pr_info/steps/step_2.md and summary.md, extend the transitional "raised `ToolFailure` or `Error` reply" outcome to the multi-module test sets `tests/test_project_dir.py` (`test_all_tools_with_a_filepath_refuse_outside_paths`), `tests/test_xml_helpers.py` (`test_name_only_a_copy_uses_is_an_error_and_changes_nothing`) and `tests/test_name_lookups.py` (dashboards, dashboard_tree, annotations rows). In step_14.md, remove the transitional alternative from these sets too.
- In pr_info/steps/step_4.md TESTS, limit the `tests/test_project_dir.py` `test_refusals` switch to `pytest.raises(ToolFailure)` to the `_list_fields` and `_save` rows and `test_no_project_folder`. The `_query` rows stay as text replies until step 5.
- In pr_info/steps/step_5.md WHERE/TESTS, add `tests/test_project_dir.py`: update `test_resolve_hyper_path_keeps_crafted_entry_inside` for the tuple that `_resolve_hyper_path` now returns, and switch the `_query` rows of `test_refusals` to `pytest.raises(ToolFailure)`.
- In pr_info/steps/step_4.md WHERE/TESTS, add `tests/test_server.py`: change its failure checks on `tableau_save_workbook` and `tableau_list_fields` (the `startswith("Error")` / `"Error" in result` assertions) to `pytest.raises(ToolFailure)`.
- In pr_info/steps/step_8.md WHERE/TESTS, add `tests/test_round_trips.py` `test_create_worksheet_unknown_measure_filter`: change it to `pytest.raises(ToolFailure)` with a match on the 'Could not resolve fields:' message.
- In pr_info/steps/step_4.md, make the save conversion also catch `_UNREADABLE` (`zipfile.BadZipFile`, `zlib.error`, etc.) around the source read and `_write_twbx`, convert it with `_unreadable`, and add a test for a `.twbx` damaged on disk between read and save.

**Changes**:

applied
applied
applied
applied
applied
applied
applied

## Round 3 — 2026-12-26

**Findings**:

pr_info/steps/step_4.md:110 — high — The planned save test can't reach the code it targets. The test reads and edits a `.twbx`, then overwrites the file on disk with non-zip bytes (or a zip without a `.twb` entry) and expects `Could not read`. `_save_workbook_to_disk` calls `_check_unchanged` first (workbook_io.py:236), and the new bytes change the file's mtime and size. So the save fails with "changed on disk", the edits are discarded, and the new `_UNREADABLE_ARCHIVE` clause (step_4.md:47-55) never runs. Fix: the TESTS item must keep the stored stamp (write bytes of the same size, then `os.utime(ns=...)` back to the stored mtime) or monkeypatch `_read_twb_bytes`/`_write_twbx` to raise. It should also say that this path only runs when the stamp is unchanged.

**Decisions**:

tasks

- In pr_info/steps/step_4.md TESTS (around line 110), rewrite the damaged-`.twbx` save test so it reaches the `_UNREADABLE_ARCHIVE` clause. `_check_unchanged` runs first, so the test must either keep the stored stamp (overwrite with bytes of the same size, then `os.utime(ns=...)` back to the stored mtime) or monkeypatch `_read_twb_bytes`/`_write_twbx` to raise. Also state that this path runs only when the file's stamp is unchanged.

**Changes**:

applied
applied

## Round 4 — 2026-12-26

**Findings**:

pr_info/steps/step_10.md:22 — high — Step 10 misses `sets.py:385`: `tableau_remove_set` replies "Set '…' not found in datasource '…'." with no `Error` prefix, so the source scan can't find it. The issue says a named thing a remove tool can't find stays an error. Step 10 neither converts it nor adds an explicit test, yet its own client row (`tableau_remove_set` with an unknown set → `not found`) depends on it raising.
pr_info/steps/step_10.md:17 — high — Two rows in `tests/test_failed_calls.py` fail only because of `except Exception` in `groups_bins.py`. `group` (`groups={"North": 1}`) raises `TypeError` at `for member_val in members`. `bin` (`bin_size=inf`, which passes `gt=0`) raises `OverflowError` at `int(params.bin_size)`. Once step 10 deletes those blocks, both exceptions reach the step 2 `_outcome` helper, which only catches `ToolFailure`, so both rows fail. Step 10 needs input checks that raise `ToolFailure`: every group's members must be a list of text, and `bin_size` must be finite. It also needs an explicit test for each.
pr_info/steps/summary.md:155 — medium — The routine deletes every `except Exception` block but says nothing about failure tests whose only failure path today is that catch-all: a user-input error that surfaces as `TypeError` or `OverflowError`. The rule should be: add an explicit check that raises `ToolFailure` for such user-input errors. Don't make the test expect the raw exception.

**Decisions**:

tasks

- In pr_info/steps/step_10.md, add `sets.py:385`, the reply from `tableau_remove_set` "Set '…' not found in datasource '…'.", to the failures that must raise `ToolFailure`, and add an explicit test for it. The source scan misses it because it has no `Error` prefix, and the step's own client row depends on it.
- In pr_info/steps/step_10.md, add input checks to `groups_bins.py` that raise `ToolFailure` before the `except Exception` blocks are deleted. Every group's members must be a list of text, which covers the `groups={"North": 1}` `TypeError`. `bin_size` must be finite, which covers the `bin_size=inf` `OverflowError`. Add an explicit test for each so the `group` and `bin` rows in `tests/test_failed_calls.py` keep passing through `_outcome`.

**Changes**:

applied
applied
applied

## Round 5 — 2026-12-26

**Findings**:

`pr_info/steps/step_2.md:62` — medium — The transitional `ToolFailure`-or-`Error` outcome is scoped to "the dashboards, dashboard_tree and annotations rows" of `test_name_lookups.py`. But `test_not_found_lists_nameless_worksheet` also has `worksheets_create`/`worksheets_modify`/`worksheets_manage` rows, which convert in step 8. The handling has to cover the whole test function (all rows), or step 8 must list `tests/test_name_lookups.py` in its WHERE/TESTS. The same wording is in `pr_info/steps/summary.md:84` and `pr_info/steps/step_14.md:26`.

**Decisions**:

dismiss

**Changes**:

dismiss
