# Step 3: Install config: `mcp-coder.toml`, `ci.yml`, remove `requirements.txt`

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_3.md`.
> Every install now uses `pyproject.toml` with the `dev` extras: change the `mcp-coder.toml`
> setup step and the CI install step, and delete `requirements.txt`. No Python code changes.

## WHERE

- `mcp-coder.toml`
- `.github/workflows/ci.yml`
- `requirements.txt` (deleted)

## WHAT

### `mcp-coder.toml`

- Line 1: keep `# mcp-coder settings.`; delete the stale sentence
  "Kept out of pyproject.toml so that upstream files stay unchanged."
- `[tool.mcp-coder.setup]`: delete the stale comment
  "# Replaces the default install, which fails on the build backend named in pyproject.toml."
- Delete the two comments about `mcp<2` and `pytest, pytest-json-report` (their arguments go).
- The `deps` step becomes:

  ```toml
  { name = "deps", argv = ["uv", "pip", "install", "--python", ".venv", "-e", ".[dev]"], inputs = ["pyproject.toml"] },
  ```

- The `venv` step, `format_code`, the toolkit and the bindings table stay unchanged, including
  the comments "Off until the project declares a formatter ..." and "No automatic checks yet ..."
  (#8 removes them).

### `.github/workflows/ci.yml`

The `unit-tests` job (job id and the name comment unchanged) ends with:

```yaml
      - name: Install the server with dev extras
        run: python -m pip install ".[dev]"
      - run: python -m pytest -rs tests
```

Remove the comment "`python -m pytest` puts the checkout on sys.path, so the tests import
./server.py." (`pythonpath = ["src"]` in `pyproject.toml` now covers it).

### `requirements.txt`

Delete with `delete_this_file`. Its four runtime dependencies are already in `pyproject.toml`.

## HOW

- Precondition: `pyproject.toml` has `[project.optional-dependencies] dev` (step 2). If not, write
  one line to `pr_info/.blocked.txt` and stop.
- After the edits, search the repo for `requirements.txt`: the only remaining hits must be in
  `README.md` (step 4 removes them).

## ALGORITHM

```
edit mcp-coder.toml: header sentence, two stale setup comments, deps argv + inputs
edit ci.yml: step name, run line, remove sys.path comment
delete requirements.txt
```

## DATA

None.

## TESTS

- Test files to write or change: none (config only).
- The existing suite must still pass.
- Slow / integration tests: none. The new setup step takes effect on the next `mcp-coder setup`
  (after merge); CI runs the new install step on push.
