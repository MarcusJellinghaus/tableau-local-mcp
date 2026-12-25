# Step 3: Tool config, CI, file-size allowlist, `.gitignore`

## LLM prompt

Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_3.md`: add the ruff, mypy,
pylint, pytest and formatter config to `pyproject.toml`, extend `.github/workflows/ci.yml`, create
`.large-files-allowlist` and add the cache folders to `.gitignore`. `src/` must come out clean.
Findings in `tests/*.py` are expected: leave them for step 4. Don't touch `mcp-coder.toml` (step 5).
One commit.

## Precondition

mypy and pytest-xdist must be installed in `.venv` (from the dev extra that was applied to
`pyproject.toml` during planning). If `run_mypy_check` reports that mypy
is not available, or pytest fails because `-n` is unknown, write one line to `pr_info/.blocked.txt`
and stop.

## WHERE

- `pyproject.toml`: new tables after `[tool.setuptools_scm]`. `[tool.pytest.ini_options]` gets extended.
- `.github/workflows/ci.yml`: extended.
- `.large-files-allowlist`: new, in the repository root.
- `.gitignore`: four lines added.

## WHAT

### `pyproject.toml`

```toml
[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["src"]
addopts = "-n auto --strict-markers"

[tool.ruff]
target-version = "py311"
line-length = 88

[tool.ruff.lint]
# preview is needed for the DOC rules (pydoclint)
preview = true
explicit-preview-rules = true   # preview rules fire only when selected by exact code
select = [
    "D",
    "ANN",
    # DOC rules are preview-only; with explicit-preview-rules they must be listed by exact code.
    "DOC201", "DOC202", "DOC402", "DOC403", "DOC501", "DOC502",
    "C4", "B",
    "SIM",
    "SIM905",  # preview-only, see above
    "E",
    "F",
    "S",
    "PLE",
    "PLW",
    "UP",
    "I",
]
ignore = [
    "D107",  # missing docstring in __init__ (redundant with the class docstring)
    "ANN401",  # Any is correct at library boundaries; mypy strict covers the rest
    "E501",  # line length is owned by the formatter
]

[tool.ruff.lint.per-file-ignores]
# tests: assert is the pytest idiom (S101); S105/S106/S108 fire on fake
# credentials and "/tmp/..." literals used as test data, never opened.
"tests/**/*.py" = ["D", "DOC", "SIM117", "S101", "S105", "S106", "S108"]

[tool.ruff.lint.pydocstyle]
convention = "google"

[tool.mypy]
strict = true
warn_unreachable = true
warn_unused_configs = true
mypy_path = "src"

[[tool.mypy.overrides]]
# mcp ships no type information: covers mcp.server.fastmcp, mcp.shared.memory, mcp.types.
module = ["mcp", "mcp.*"]
ignore_missing_imports = true

[tool.pylint.main]
extension-pkg-allow-list = ["lxml"]

[tool.pylint.messages_control]
# copied verbatim from mcp-tools-py, comments included
disable = [ ... ]
enable = ["R0401"]

[tool.mcp-tools-py]
# Formatter for run_format_code and mcp-coder workflows: ruff (import sorting + ruff format)
formatter = "ruff"
```

- Copy `[tool.pylint.messages_control]` from the mcp-tools-py `pyproject.toml`
  (`read_reference_file`, reference `mcp-tools-py`).
- Add this override only if mypy on `src` + `tests` (as CI runs it) reports `tableauhyperapi` as
  missing type information. Its package ships no `py.typed`. A run on `src` alone can't show it:
  `server.py`'s `# mypy: ignore-errors` header hides the error there. The imports that report it
  are in `tests/conftest.py` and `tests/test_server.py`. This step owns the override; step 4
  doesn't add one.
  ```toml
  [[tool.mypy.overrides]]
  module = ["tableauhyperapi", "tableauhyperapi.*"]
  ignore_missing_imports = true
  ```
- Don't add an override for `tableau_local_mcp.server`, a ruff per-file-ignore for it, or a
  `markers` list.
- Don't add any `[tool.mcp-coder*]` table here.

### `.large-files-allowlist`

```
# Files allowed to exceed the 600-line limit of the file-size check.

# Legacy module, until it is split into modules.
src/tableau_local_mcp/server.py

# Tool snapshot: generated test data.
tests/tool_snapshot.json
```

### `.gitignore`

Add a `# Tool caches` block: `.mypy_cache/`, `.ruff_cache/`, `.pytest_cache/`, `.coverage*`.

### `.github/workflows/ci.yml`

Keep the header comment, `on:`, `permissions: contents: read` and the `unit-tests` job exactly as
they are (job id, name, `python -m pip install ".[dev]"`). Add two jobs:

```yaml
  # PR only: pr_info/ is allowed on branches, not in a merge.
  check-forbidden-folders:
    runs-on: ubuntu-latest
    if: github.event_name == 'pull_request'
    steps:
    - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
    - name: Check for forbidden folders in PR
      run: |
        <script copied from mcp-tools-py ci.yml, keeping only the
         check_forbidden_folder calls for "pr_info" and ".scratch";
         drop the sample_project folder check and the __init__.py file check>

  # Push only: first-line checks. fail-fast: false lets every check finish.
  push-checks:
    runs-on: ubuntu-latest
    if: github.event_name != 'pull_request'
    strategy:
      fail-fast: false
      matrix:
        check:
          - {name: "ruff-format", cmd: "ruff version && ruff format --check src tests"}
          - {name: "ruff", cmd: "ruff version && ruff check src tests"}
          - {name: "mypy", cmd: "mypy --version && mypy --strict src tests"}
          - {name: "pylint", cmd: "pylint --version && pylint --jobs 0 ./src ./tests"}
          - name: "file-size"
            cmd: "mcp-coder check file-size --max-lines 600 --allowlist-file .large-files-allowlist"
            # PyPI releases can lag behind mcp-coder HEAD: install it and its siblings from git, in one call.
            install: >-
              pip install
              "mcp-coder @ git+https://github.com/MarcusJellinghaus/mcp_coder.git"
              "mcp-workspace @ git+https://github.com/MarcusJellinghaus/mcp-workspace.git"
              "mcp-coder-utils @ git+https://github.com/MarcusJellinghaus/mcp-coder-utils.git"
    name: ${{ matrix.check.name }}
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
      - uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 # v7.1.0
        with:
          python-version: "3.11"
      - name: Install dependencies
        run: ${{ matrix.check.install || 'python -m pip install ".[dev]"' }}
      - name: Run ${{ matrix.check.name }}
        run: ${{ matrix.check.cmd }}
```

## HOW

- The check jobs get their names from `matrix.check.name`, so the required-check names are
  `ruff-format`, `ruff`, `mypy`, `pylint`, `file-size`.
- `unit-tests` already runs `python -m pytest -rs tests`; `addopts` now adds `-n auto --strict-markers`.

## ALGORITHM

```
write the config, allowlist, .gitignore lines and CI jobs above
run mypy on src + tests: if tableauhyperapi is reported as missing type information -> add its override, re-run
  (test findings of other kinds are left for step 4)
ruff, mypy, pylint on src -> no findings (header lines cover server.py)
file-size check with max_lines=600 -> passes with the allowlist
scratch probe (below) -> ruff and mypy each report the planted error; delete the probe
run the test suite (now parallel)
```

## DATA

None.

## TESTS

- Test files: none to write or change.
- Scratch probe required by the issue: `.scratch/probe_tooling_8.py`, e.g.
  ```python
  """Probe: one lint error and one type error."""

  import os  # F401: unused import

  count: int = "three"  # mypy: incompatible assignment
  ```
  - `run_ruff_check(target_directories=[".scratch"], extra_args=["--no-respect-gitignore"])` reports F401.
  - `run_mypy_check(target_directories=[".scratch"])` reports the assignment.
  - Then delete the probe with `delete_this_file`.
- The full suite passes under `-n auto`; the tool snapshot is unchanged.
- Slow or integration tests: none.
