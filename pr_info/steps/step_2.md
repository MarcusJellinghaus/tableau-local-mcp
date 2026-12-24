# Step 2: Fix the build backend and declare the server module

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_2.md`).
> Step 1 (mcp pin) is already committed. Implement step 2 only: fix the build backend in
> `pyproject.toml` and add `[tool.setuptools] py-modules = ["server"]`.
> First write the scratch probe described below and run it to see it fail, then edit
> `pyproject.toml`, rerun the probe until it passes, delete the probe, and commit only
> `pyproject.toml`. Change nothing else in the file.

## WHERE

- `pyproject.toml` — `[build-system]` table and a new table at the end of the file
- Probe (not committed): `.scratch/test_probe_issue2_install.py`

## WHAT

Edits (exact text, nothing else changes):

- `[build-system]`:
  `build-backend = "setuptools.backends._legacy:_Backend"` → `build-backend = "setuptools.build_meta"`
- Append at the end of the file, after `[build-system]`, separated by one blank line:

  ```toml
  [tool.setuptools]
  py-modules = ["server"]
  ```

Probe functions (same helper as step 1; the probe file is self-contained):

```python
FILES = ["pyproject.toml", "requirements.txt", "README.md", "LICENSE", "server.py"]

def install_and_count(tmp_path: Path, pip_args: list[str], import_cwd: Path) -> int: ...
def test_pip_install_dot_lists_80_tools(tmp_path: Path) -> None: ...
def test_requirements_install_lists_80_tools(tmp_path: Path) -> None: ...
```

## HOW

- Same stdlib-only probe as step 1 (`venv` via `sys.executable`, venv Python under
  `Scripts` on Windows, `bin` elsewhere, repo root = `Path(__file__).resolve().parents[1]`).
- `pip install .` is run on the **copy** (`pip install <copy>`), never in the checkout.
- The import runs with `cwd` = a separate empty folder (`tmp_path / "outside"`), so Python
  cannot find the copied `server.py` and must use the installed module.
- Each test gets its own `tmp_path`, so each install uses a fresh venv.
- Run: `run_pytest_check(extra_args=["-p", "no:cacheprovider", ".scratch/test_probe_issue2_install.py"], timeout_seconds=900)`.

## ALGORITHM

```
copy = tmp_path / "copy"; copy FILES from repo root into copy
env = tmp_path / "env"; create venv with sys.executable
run env_python -m pip install <pip_args>          (check=True)
out = run env_python -c "import asyncio, server; print(len(asyncio.run(server.mcp.list_tools())))"
      with cwd=import_cwd                         (check=True, capture stdout)
return int(out.strip())
```

Tests:
- `pip install .`: `install_and_count(tmp_path, [str(copy)], import_cwd=tmp_path / "outside") == 80`
- requirements (regression check of step 1): `install_and_count(tmp_path, ["-r", str(copy / "requirements.txt")], import_cwd=copy) == 80`

## DATA

- `install_and_count` returns the tool count as `int`; each test asserts `== 80`.
- On subprocess failure, `CalledProcessError` surfaces pip / import output in the test report.

## TDD order

1. Write the probe, run it → expected failure: `pip install <copy>` fails because the
   backend `setuptools.backends._legacy:_Backend` can't be imported.
2. Edit `pyproject.toml`.
3. Rerun → both tests pass with 80 tools.
4. Delete `.scratch/test_probe_issue2_install.py` (`delete_this_file`).
5. Commit `pyproject.toml` with message `fix: use setuptools.build_meta and declare server module`.

If the probe can't run (pytest or network missing), skip it and continue with the edit
and the commit — this is not a block.
If the probe runs and still fails after the edit for a reason other than network, write one
line to `pr_info/.blocked.txt` and stop.

## TESTS

- Test files to write or change in the repository: none (scratch probe only, deleted after the step).
- Slow / integration tests exercising this step: the scratch probe above (network, fresh venvs).
