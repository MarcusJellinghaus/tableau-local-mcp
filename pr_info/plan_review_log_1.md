# review-plan review log 1

## Round 1 — 2026-12-25

**Findings**:

`pr_info/steps/summary.md:57` — medium — The ruff fix list `select=["UP006", "UP035", "UP045", "F541"]` cannot remove imports that become unused, because only `F401` does that (analytical, not probed). This is certain in step 2: `typing.Optional` is not a `UP035` target, and the issue lists no `UP035` for `dashboard_layout.py`, so `from typing import Optional` stays and is then flagged by `F401`. Add `F401` to the select, or say the import is edited by hand. The same claim is in `pr_info/steps/step_2.md:32-33`, `pr_info/steps/step_1.md:41` and `pr_info/steps/step_3.md:33`.
`pr_info/steps/summary.md:97` — low — The nameless-worksheet scenario records the caught error, whose text includes `sequence item N`. N depends on where `None` falls in the set. On Python 3.11, which `requires-python` allows, `hash(None)` comes from the object's memory address, and `PYTHONHASHSEED` does not fix it. A baseline taken in step 1 may then fail to match in steps 2 and 3 if they run in another process or after a reboot. Replace the item index in that output with a placeholder, or note that the run needs Python 3.12 or later.

**Decisions**:

tasks

- In pr_info/steps/summary.md:57, and in the same claim at pr_info/steps/step_1.md:41, pr_info/steps/step_2.md:32-33 and pr_info/steps/step_3.md:33, add "F401" to the ruff fix select list (select=["UP006", "UP035", "UP045", "F541", "F401"]). Today the text says the listed rules remove imports that become unused, but only F401 removes them. In step 2, `from typing import Optional` in dashboard_layout.py would otherwise stay in place and then be flagged.
- In pr_info/steps/summary.md:97, make the nameless-worksheet scenario's recorded output deterministic. Replace the `sequence item N` index in the captured error text with a placeholder, or normalize it before comparing, so that a baseline taken in step 1 still matches in steps 2 and 3 when set iteration order changes between processes.

**Changes**:

applied
applied
applied

## Round 2 — 2026-12-25

**Findings**:

`pr_info/steps/summary.md:96` — medium — Both probe workbook variants contain the nameless worksheet. The "No windows" variant is "the main variant without `<windows>`", so it has the nameless worksheet too. As a result, the regular `return f"Error: Worksheet '…' not found. Available: …"` branch of `tableau_create_dashboard` can never run: with `None` in `existing_ws`, every unknown-worksheet call raises instead. This is the one line that gets the inline `# type: ignore`. It also contradicts "Scenarios cover every branch … every listed error return" (`summary.md:97`). Fix: remove the nameless worksheet from one variant, or add a third variant without it, and add a create-with-unknown-worksheet scenario on that variant. Mirror the change in the step 1 probe spec.

**Decisions**:

tasks

- Make the regular unknown-worksheet error branch of tableau_create_dashboard reachable in the probe. In pr_info/steps/summary.md:96, remove the nameless worksheet from the "No windows" variant, or add a third workbook variant without it. Then add a scenario that calls create-dashboard with an unknown worksheet name on that variant and records the `Error: Worksheet '…' not found. Available: …` return. Mirror both changes in the step 1 probe spec, so that the claim at summary.md:97 that scenarios cover every listed error return holds.

**Changes**:

applied
applied

## Round 3 — 2026-12-25

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
