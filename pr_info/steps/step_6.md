# Step 6: LLM test case SAVE-07

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_6.md`) only.
Steps 1 to 5 are done: `fingerprint()` in `tests/check_samples.py` exists.
Change the test first, then the setup and the plan. One commit: tests, implementation, checks passing.

## WHERE

- Modified: `tests/llm_test_setups.py`
- Modified: `tests/LLM_TEST_PLAN.md`
- Modified: `tests/test_llm_test_run.py` (`test_select`)

## WHAT

- `tests/llm_test_setups.py`:
  - `from check_samples import fingerprint`;
  - `BEFORE["SAVE-07"] = _with(*fingerprint())`, placed after `"SAVE-06"`.
- `tests/LLM_TEST_PLAN.md`:
  - the SAVE-07 row: empty its last ("Waits for") cell;
  - the "Waits for" table: the row `| #92, #96 | Fingerprints, compact replies |` becomes `| #96 | Compact replies |`.
- `tests/test_llm_test_run.py`, `test_select`: SAVE-07 is no longer refused.

## HOW

- `_with` applies the replacements through `_edit`, which raises if an `old` text is missing. The setup therefore fails loudly if the sample changes.
- `fingerprint()` uses the prefixed form, as Tableau writes it, with dummy IDs.

## ALGORITHM

none

## DATA

`test_select`, new expectations:

```python
cases, refused = select(plan, ["SAVE-07", "CLEAR-03", "CLEAR-01"], core=False)
assert sorted(case.id for case in cases) == ["CLEAR-01", "SAVE-07"]
assert len(refused) == 1
```

## Precondition

If `CLEAR-03` is not refused by `select` once SAVE-07 runs, write one line to
`pr_info/.blocked.txt` and stop.

## TESTS

- `tests/test_llm_test_run.py`: `test_select` updated as above.
- One new test in `tests/test_llm_test_run.py`, next to `test_select`: `BEFORE["SAVE-07"](tmp_path)` on a copy of `SAMPLE` in `tmp_path`, after which `find_fingerprints` reports 9 names.

Slow or integration tests: none (the LLM runner itself is not run).
