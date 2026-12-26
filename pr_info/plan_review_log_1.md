# review-plan review log 1

## Round 1 — 2026-12-26

**Findings**:

`pr_info/steps/step_4.md:23` — medium — The plan keeps the target lookup as `root.findall(".//worksheet")`, which also finds `<worksheet>` elements nested in stories. The issue's constraint says to search only the direct children of `<worksheets>`. The lookup should use `./worksheets/worksheet`. Otherwise a case-insensitive `old_name` with no top-level match can pick a story's nested element, and that element is then passed as `own` to `_check_sheet_name`, which never sees it.
`pr_info/steps/step_6.md:19` — low — For the dashboard tools, the step doesn't say that `except ValueError` must sit right around the `_check_sheet_name` call, as step 3 does. Without that, the tools' general `except Exception` returns `Error: ValueError: A ... already exists.`, which differs from the required error text.

**Decisions**:

tasks

- In pr_info/steps/step_4.md (around line 23), change the target worksheet lookup from `root.findall(".//worksheet")` to `root.findall("./worksheets/worksheet")` so only direct children of `<worksheets>` are searched (per the issue's constraint), and note that this ensures the element passed as `own` to `_check_sheet_name` is one it actually considers.
- In pr_info/steps/step_6.md (around line 19), state explicitly for the dashboard tools that `except ValueError` must wrap the `_check_sheet_name` call directly (mirroring step 3), returning the required error text, so the tools' generic `except Exception` handler does not produce `Error: ValueError: A ... already exists.`

**Changes**:

applied
applied
applied

## Round 2 — 2026-12-26

**Findings**:

pr_info/steps/step_4.md:69 — medium — The issue says a window without a class matches neither kind and is left alone. That applies to rename, remove and duplicate, but only step 5 tests it, and only for remove. Add a test that a classless window named "Sheet 1" stays unchanged when the worksheet is renamed.
pr_info/steps/step_7.md:40 — medium — Same gap for the dashboard tools: no test shows that a classless window named like the dashboard is left alone by dashboard rename and remove. The new `class == "dashboard"` condition in this step is what makes that true, so it needs a test.

**Decisions**:

tasks

- In pr_info/steps/step_4.md (around line 69), add a test that a classless `<window>` named "Sheet 1" stays unchanged when the worksheet "Sheet 1" is renamed.
- In pr_info/steps/step_7.md (around line 40), add tests that a classless `<window>` with the dashboard's name stays unchanged by dashboard rename and by dashboard remove. These tests cover the new `class == "dashboard"` condition.

**Changes**:

applied
applied
applied

## Round 3 — 2026-12-26

**Findings**:

`pr_info/steps/step_5.md:43` — medium — The test with a classless window doesn't say where that window sits. If it comes after the worksheet's window, the old code still passes, because the loop stops at the first window with the name. Place it before the worksheet's window, as step 7 does, so the test fails without the `class == "worksheet"` condition.

**Decisions**:

dismiss

**Changes**:

dismiss
