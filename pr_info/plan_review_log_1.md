# review-plan review log 1

## Round 1 — 2026-12-26

**Findings**:

pr_info/steps/step_2.md:118 — medium — The unknown-param check is written as the literal `` extra-thing: `42` ``. The list tool formats a detail as ``**{label}:** `{value}` `` (line 53), so its output is ``**extra-thing:** `42` ``, which does not contain that literal. The test fails for list as written. Assert through a per-tool detail format added to `Tool`, like the other line formats.
pr_info/steps/step_4.md:42 — low — The datasource-action field-search test uses `_ds_action`, which writes an `<action>` tag. `root.findall(".//action")` already finds that tag today, so the test passes before the change and does not test `root.iter(*_ACTION_TAGS)` for the datasource case. State that it is a regression guard, or also use a non-`action` tag such as `edit-parameter-action` in the datasource.
pr_info/steps/summary.md:20 — low — It says `action_describe.py` imports `xml_helpers`, but neither the moved code nor `_ref_caption` uses it. Step 1 (line 35) and the new architecture import rule (step_1.md:46) name only `action_xml`. Make the summary match.

**Decisions**:

tasks

- In pr_info/steps/step_2.md:118, replace the literal `extra-thing: `42`` unknown-param assertion with one built from a per-tool detail format on `Tool` (like the other line formats), so the list tool's ``**extra-thing:** `42` `` output matches and the test passes for every tool.
- In pr_info/steps/step_4.md:42, change the datasource-action field-search test to use a non-`action` tag (e.g. `edit-parameter-action`) inside the datasource, so it fails before the change and proves `root.iter(*_ACTION_TAGS)` covers the datasource case.
- In pr_info/steps/summary.md:20, remove the claim that `action_describe.py` imports `xml_helpers`; state it imports only `action_xml`, matching step_1.md:35 and the import rule at step_1.md:46.

**Changes**:

applied
applied
applied
applied

## Round 2 — 2026-12-26

**Findings**:

pr_info/steps/step_3.md:26 — low — The longer docstrings for remove (here), list and analyse (step_2.md:57) and field search (step_4.md:30) count toward `TOOL_LIST_LIMIT` (80,400 characters, about 5% headroom), which `test_tool_list_size_budget` in `tests/test_mcp_client.py` checks. No step mentions it. Keep the net growth small, or raise the limit in the same step if the test fails.

**Decisions**:

dismiss

**Changes**:

dismiss
