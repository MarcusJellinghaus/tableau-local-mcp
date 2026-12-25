# review-implementation review log 1

## Round 1 — 2026-12-25

**Findings**:

tests/test_round_trips.py:117 — low — the test suppresses the error with `# type: ignore[call-arg]` instead of fixing it; same at line 132. The issue asks for real fixes in tests. Building the input with `server.CreateWorksheetInput.model_validate({...})` would type-check without a suppression and test the same thing.

**Decisions**:

tasks

- In tests/test_round_trips.py at lines 117 and 132, remove the `# type: ignore[call-arg]` suppressions. Build the inputs with `server.CreateWorksheetInput.model_validate({...})` (same field values) so the code passes mypy strict with no suppression and the tests still check the same behaviour. Then run mypy and pytest on the tests to confirm.

**Changes**:

applied
applied

## Round 2 — 2026-12-25

**Findings**:

tests/conftest.py:39 — low — The issue asks for real fixes in the tests, but the S608 (SQL built with an f-string) finding is silenced with an inline `# noqa: S608`. The same suppression is at tests/test_server.py:226. Writing the rows with Hyper's `INSERT INTO "public"."t" SELECT generate_series(1, 50)` (or with an `Inserter`) removes both the f-string and the suppression. This is the same kind of issue as round 1's `# type: ignore` finding, which was fixed.

**Decisions**:

tasks

- Remove the `# noqa: S608` suppressions at tests/conftest.py:39 and tests/test_server.py:226 by rewriting the row inserts so they no longer build SQL with an f-string. Use either a fixed SQL statement such as `INSERT INTO "public"."t" SELECT generate_series(1, 50)`, or `tableauhyperapi.Inserter`, and keep the same rows and table name. Then run ruff, mypy and pytest on the tests: ruff must pass with no S608 suppression, and the affected tests must still pass.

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
