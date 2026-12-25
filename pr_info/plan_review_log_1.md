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
