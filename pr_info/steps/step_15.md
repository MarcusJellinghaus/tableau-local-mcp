# Step 15: LLM test run judges failures by `isError`

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_15.md`):
the LLM test runner stops treating replies that start with `Error` as failures and uses
only the tool result's error flag; update `tests/LLM_TEST_PLAN.md` to match. Write the
test change first. One commit.

## WHERE

- `tests/llm_test_run.py`
- `tests/test_llm_test_run.py`
- `tests/LLM_TEST_PLAN.md`

## WHAT

- `tests/llm_test_run.py`: delete `_ERROR_TEXT` and its comment; in `read_event` a
  `tool_result` counts as an error only when `block.get("is_error")` is true.
- `tests/LLM_TEST_PLAN.md`, line ~81: replace "#88: until it is merged, failures are
  judged by the reply text; afterwards also by `isError`." with the state after this
  issue: a failed call is the one the client reports as an error (`isError`).

## HOW

No change to how the transcript is read otherwise.

## ALGORITHM

```
if block.get("type") == "tool_result" and block.get("is_error"):
    outcome.errors.append(result text)
```

## DATA

`Outcome.errors` holds the text of results flagged as errors.

## TESTS

`tests/test_llm_test_run.py::test_events_become_an_outcome`: the failed result gets
`"is_error": True`; add a result whose text starts with `Error` without the flag and
assert it is not counted.

Slow or integration tests: none.
