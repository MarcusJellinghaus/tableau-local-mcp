# review-plan review log 1

## Round 1 — 2026-12-25

**Findings**:

pr_info/steps/step_1.md:50 — medium — The dump-diff check isn't automated: the probe only writes `issue34_dump_diff.txt`, and steps 1–5 confirm "only the allowed texts differ" by reading that file. The planning principles say "No manual tests". The probe should hold the twelve allowed `path → new text` entries. Each run should assert that every differing entry is one of them with the exact text. Step 5 should assert that all twelve are present.
pr_info/steps/step_1.md:50 — low — The diff rule "every differing flattened tools entry" doesn't say to compare the union of keys from baseline and current. The ten model `description` keys don't exist in the baseline at all. A loop over baseline keys only would silently miss them.
pr_info/steps/step_1.md:113 — low — The TESTS list for step 1 doesn't say that the existing `tableau_set_color_palette` test (the only test calling `encodings.py`) or the full suite must stay green. Step 2 names its matching test (`tableau_format_field`) explicitly.

**Decisions**:

tasks

- In pr_info/steps/step_1.md (around line 50), make the dump-diff check an automated assertion instead of a manual read of issue34_dump_diff.txt. The probe holds the twelve allowed `path -> new text` entries as data. Every run asserts that each differing flattened tools entry is one of those entries and has exactly the expected text. Step 5 also asserts that all twelve entries are present. Update steps 2-5 so they say the probe assertion passes, not that someone read the diff file.
- In the same dump-diff rule in pr_info/steps/step_1.md, say that the comparison covers the union of baseline and current flattened keys. A key that exists on only one side counts as differing. This is what catches the ten new model `description` keys, which do not exist in the baseline.

**Changes**:

applied
applied
applied

## Round 2 — 2026-12-25

**Findings**:

pr_info/steps/step_1.md:121 — medium — The baseline sanity check only requires calls 1, 2, 4, 7 and 10 to succeed. Later TESTS items assume more calls reach their success paths: step 3 assumes call 9 runs `_get_rule`; step 4 assumes calls 10–14, so call 11 actually removes a line (the `getparent()` guard) and calls 12–14 succeed; step 5 assumes calls 16 and 17 run the replace and add paths. If one of those calls errors in the baseline, the comparison still passes but never runs the changed code. Fix: assert that no baseline output starts with `Error`. The tool-specific prefixes "Error applying theme" and "Error setting tooltip" also start with `Error`, so one check covers them. Also assert that call 11 does not return "No reference lines found".
pr_info/steps/step_5.md:67 — medium — Step 5 says to copy the old → new lines from `.scratch/issue34_dump_diff.txt` into "the PR description". No PR exists at step 5, and the next line of the same algorithm deletes that file. So the dump diff the issue wants listed in the PR is gone before PR creation. Fix: save the diff lines to a `pr_info/` file that the PR step reads, or say explicitly that the PR description uses the summary's "Client-visible text changes" table, checked against the diff file before it is deleted.

**Decisions**:

tasks

- In pr_info/steps/step_1.md (around line 121), tighten the baseline sanity check. Assert that no baseline call output starts with `Error`. That one check also covers the 'Error applying theme' and 'Error setting tooltip' prefixes. Also assert that call 11 does not return 'No reference lines found'. Together these make sure calls 9, 11-14, 16 and 17 reach the success paths that steps 3-5 depend on.
- In pr_info/steps/step_5.md (around line 67), stop telling the step to copy diff lines into 'the PR description', because no PR exists at that point and the diff file is deleted next. Instead, say that the summary's 'Client-visible text changes' table in pr_info is checked against `.scratch/issue34_dump_diff.txt` before that file is deleted. The PR description later takes the old -> new text list from that table.

**Changes**:

applied
applied
applied

## Round 3 — 2026-12-25

**Findings**:

Review finished: the plan covers every requirement in issue #34, and the code matches what the plan assumes.

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
