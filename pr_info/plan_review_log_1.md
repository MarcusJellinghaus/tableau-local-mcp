# review-plan review log 1

## Round 1 — 2026-12-26

**Findings**:

pr_info/steps/step_1.md:51 — medium — `aliases_elem = col.find("aliases") or new one` relies on lxml element truthiness. An empty `<aliases/>` counts as false, so a second `<aliases>` would be created, and lxml warns on this test. The plan should say `if (aliases_elem := col.find("aliases")) is None: …`.
pr_info/steps/step_1.md:60 — low — "The unknown-field check stays first" contradicts the ALGORITHM (lines 49–50), which checks for empty aliases and non-text values before the field lookup. State one order so the implementer doesn't have to guess which error wins.
pr_info/steps/step_1.md:16 — low — The fallback of moving alias tests into `tests/tools/test_field_aliases.py` breaks the knowledge-base rule of one test file per module. It would also mix a test move into a behaviour commit. Either drop the fallback or name the size allowlist as the alternative.

**Decisions**:

tasks

- In pr_info/steps/step_1.md:51, replace `aliases_elem = col.find("aliases") or new one` with an explicit None check, e.g. `if (aliases_elem := col.find("aliases")) is None: aliases_elem = <create new <aliases> sub-element>`. Add a note that lxml element truthiness must not be used, because an empty `<aliases/>` is falsy.
- In pr_info/steps/step_1.md, make the validation order in the ALGORITHM (lines 49–50) match the text at line 60. Pick one order (e.g. unknown-field check first, then empty aliases, then non-text values), state it in both places, and say which error wins when several apply.
- In pr_info/steps/step_1.md:16, drop the fallback of moving alias tests into `tests/tools/test_field_aliases.py`. If the test file exceeds the size limit, the alternative is to add it to the large-files allowlist, keeping one test file per module.

**Changes**:

applied
applied
applied

## Round 2 — 2026-12-26

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
