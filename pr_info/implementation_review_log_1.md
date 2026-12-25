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
