# Step 5: CI checks: uv install, import-linter, vulture, `pr-checks`

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_5.md`: in
> `.github/workflows/ci.yml`, add the header comment, switch `push-checks` to the uv install, add
> the `import-linter` and `vulture` entries and add the `pr-checks` job with `deptry`. Don't rename
> existing jobs. Run the project's checks, then commit (one commit).

## WHERE

`.github/workflows/ci.yml`: header comment, job `push-checks`, new job `pr-checks` after it.

## WHAT

**Header comment** (replaces the line "Job names may become required-check names: …"):

```yaml
# Which job runs on which event:
#   Feature push         → push-checks, unit-tests
#   Pull request         → check-forbidden-folders, check-sensitive-files, pr-checks, unit-tests
#   Main push / dispatch → push-checks, pr-checks, unit-tests
# Every check runs at least once before merge, on push or on PR.
# Job names may become required-check names: don't rename them, and never skip a check with a
# step-level `if`.
```

**`push-checks`**, two new matrix entries (after `pylint`, before `file-size`):

```yaml
- {name: "import-linter", cmd: "uv pip show import-linter | grep Version && lint-imports"}
- {name: "vulture", cmd: "vulture --version && vulture src tests vulture_whitelist.py --min-confidence 60"}
```

Steps of `push-checks`:

```yaml
- uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
- name: Install uv
  uses: astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951 # v10.4.2
  with:
    enable-cache: false
- uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 # v7.1.0
  with:
    python-version: "3.11"
- name: Install dependencies
  run: ${{ matrix.check.install || 'uv pip install --system ".[dev]"' }}
- name: Run ${{ matrix.check.name }}
  run: ${{ matrix.check.cmd }}
```

`file-size` keeps its own `install:` (a full `pip install` from git): `matrix.check.install` holds a
full command here, not an extras string as in mcp-coder.

**`pr-checks`** (new), same steps as `push-checks`:

```yaml
# Backup checks: run on PR, main push and dispatch.
pr-checks:
  runs-on: ubuntu-latest
  if: github.event_name != 'push' || github.ref == 'refs/heads/main'
  strategy:
    fail-fast: false
    matrix:
      check:
        - {name: "deptry", cmd: "deptry --version && deptry src"}
  name: ${{ matrix.check.name }}
  steps: # same five steps as push-checks
```

## HOW

- No "Environment info" step, no `tools/read_github_deps.py` call.
- `uv pip show` needs uv, which `setup-uv` provides in both jobs.

## ALGORITHM

None (declarative YAML).

## DATA

Check names in GitHub: `import-linter`, `vulture`, `deptry` (from `name: ${{ matrix.check.name }}`).

## TESTS

- No test files. After the commit, push the branch and verify with `check_branch_status` that
  all CI jobs pass on the push run, including existing ones such as `file-size`. The user checks
  `deptry` on the PR run.
- Slow or integration tests: none.
