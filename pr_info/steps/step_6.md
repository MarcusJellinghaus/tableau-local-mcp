# Step 6: CI coverage and test results in `unit-tests`

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_6.md`: in
> `.github/workflows/ci.yml`, switch `unit-tests` to the uv install and add coverage, the
> diff-cover report on PRs and the test-results artifact. Coverage is information only. Run the
> project's checks and tests, then commit (one commit).

## WHERE

`.github/workflows/ci.yml`, job `unit-tests` (name unchanged).

## WHAT

```yaml
# On push and on PR: the PR run is the one mcp-coder reads before a merge.
# Coverage is information only: no minimum.
unit-tests:
  runs-on: ubuntu-latest
  steps:
    - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
      with:
        fetch-depth: 0  # diff-cover compares against the base branch
    - name: Install uv
      uses: astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951 # v10.4.2
      with:
        enable-cache: false
    - uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 # v7.1.0
      with:
        python-version: "3.11"
    - name: Install the server with dev extras
      run: uv pip install --system ".[dev]"
    - name: Run unit-tests
      run: python -m pytest -rs tests --cov=src/tableau_local_mcp --cov-report=xml --junitxml=unit-tests.xml
    - name: Coverage summary
      env:
        EVENT_NAME: ${{ github.event_name }}
        BASE_REF: ${{ github.event.pull_request.base.ref }}
      run: |
        coverage report --format=markdown >> "$GITHUB_STEP_SUMMARY"
        if [ "$EVENT_NAME" = "pull_request" ]; then
          diff-cover coverage.xml \
            --compare-branch="origin/$BASE_REF" \
            --format markdown:diff-coverage.md || true
          if [ -f diff-coverage.md ]; then
            cat diff-coverage.md >> "$GITHUB_STEP_SUMMARY"
          fi
        fi
    # always(): the results matter most when pytest fails
    - name: Upload test results
      if: always()
      uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2
      with:
        name: unit-tests-results
        path: unit-tests.xml
```

## HOW

- pytest-cov combines the `-n auto` (xdist) worker data itself; `coverage.xml` feeds diff-cover.
- One coverage step with a shell `if` for the PR part: no step-level `if` on a check.
- Event values go through `env`, not into the script text (GitHub's script-injection guidance).
- The diff-cover call follows mcp-coder's, including `|| true`.
- Use `if … fi`, not `[ -f … ] && cat …`: as the last command, a false `&&` test would fail the
  step under `bash -e`.

## ALGORITHM

```
pytest with coverage -> coverage.xml, .coverage, unit-tests.xml
append coverage report (markdown) to the step summary
if pull_request:
    diff-cover against origin/<base> -> diff-coverage.md (never fails the step)
    append diff-coverage.md to the step summary if it exists
upload unit-tests.xml, also when pytest failed
```

## DATA

- Step summary: coverage table; on a PR also the diff-coverage report.
- Artifact `unit-tests-results`: `unit-tests.xml` (JUnit).

## TESTS

- No test files. Existing tests pass locally.
- After the commit, push the branch and verify with `check_branch_status` that all CI jobs pass
  on the push run (the issue's test item "All jobs pass on the push run") and that `unit-tests`
  shows the coverage summary. The user checks the diff-coverage summary on the PR run.
- Slow or integration tests: none.
