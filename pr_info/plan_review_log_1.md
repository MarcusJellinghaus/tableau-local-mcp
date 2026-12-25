# review-plan review log 1

## Round 1 — 2026-12-25

**Findings**:

pr_info/steps/summary.md:55 — medium — The header-measuring rule says only "run the project checks". It never names pylint, and `.claude/knowledge_base/python.md` says pylint is not a local gate. CI runs `pylint ./src ./tests`, so an implementer could skip pylint, leave out the `# pylint: disable=` codes on new modules, and fail CI. Name mypy, ruff and pylint explicitly as the checks that measure the header lines.
pr_info/steps/summary.md:53 — medium — "Trim stale codes from `server.py`'s header" (and the matching "trim header codes that no longer fire" lines in steps 2–5) does not say which checkers to re-run on `server.py`. That covers the `# pylint: disable=f-string-without-interpolation,unused-variable` line too. Say that ruff, mypy and pylint are re-run on `server.py` with the candidate codes removed.
pr_info/steps/step_1.md:75 — low — TESTS says "Write first: switch the test references", but the ALGORITHM (line 65) edits the tests after the real `move_symbol` ("fix test imports"). The same mismatch is in steps 3–5. Pick one order and use it in both places.

**Decisions**:

tasks

- In pr_info/steps/summary.md (around line 55), replace the generic 'run the project checks' in the header-measuring rule with an explicit list: mypy, ruff and pylint (pylint as CI runs it: `pylint ./src ./tests`). State that every new module gets the `# pylint: disable=` codes those runs report, even though the knowledge base says pylint is not a local gate.
- In pr_info/steps/summary.md (around line 53) and in the matching 'trim header codes that no longer fire' lines in steps 2–5, say that ruff, mypy and pylint are re-run on `server.py` with the candidate codes removed. This includes the `# pylint: disable=f-string-without-interpolation,unused-variable` line. Only codes that no longer fire get removed.
- In pr_info/steps/step_1.md, make the TESTS section (line 75, 'Write first: switch the test references') and the ALGORITHM (line 65, test imports fixed after `move_symbol`) give the same order. Make the same fix in steps 3–5.

**Changes**:

applied
applied
applied
applied

## Round 2 — 2026-12-25

**Findings**:

NO FINDINGS

**Decisions**:

dismiss

**Changes**:

dismiss
