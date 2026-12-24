# Step 1: Pin mcp below 2.x, fix the build backend and declare the server module

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_1.md`).
> Implement step 1: pin `mcp>=1.0.0,<2` in `requirements.txt` and `pyproject.toml`, fix the
> build backend in `pyproject.toml` and add `[tool.setuptools] py-modules = ["server"]`.
> First write the scratch probe described below and run it to see it fail, then make the
> edits, rerun the probe until it passes, delete the probe, and commit only
> `requirements.txt` and `pyproject.toml`. Change nothing else in those files.

## WHERE

- `requirements.txt` — line 1
- `pyproject.toml` — `dependencies` list in `[project]`, `[build-system]` table, and a new
  table at the end of the file
- Probe (not committed): `.scratch/test_probe_issue2_install.py`

## WHAT

Edits (exact text, nothing else changes):

- `requirements.txt`: `mcp>=1.0.0` → `mcp>=1.0.0,<2`
- `pyproject.toml`: `"mcp>=1.0.0",` → `"mcp>=1.0.0,<2",`
- `pyproject.toml` `[build-system]`:
  `build-backend = "setuptools.backends._legacy:_Backend"` → `build-backend = "setuptools.build_meta"`
- `pyproject.toml`: append at the end of the file, after `[build-system]`, separated by one
  blank line:

  ```toml
  [tool.setuptools]
  py-modules = ["server"]
  ```

Probe functions:

```python
FILES = ["pyproject.toml", "requirements.txt", "README.md", "LICENSE", "server.py"]

def install_and_count(tmp_path: Path, pip_args: list[str], import_cwd: Path) -> int: ...
def test_pip_install_dot_lists_80_tools(tmp_path: Path) -> None: ...
def test_requirements_install_lists_80_tools(tmp_path: Path) -> None: ...
```

## HOW

- Probe uses only stdlib: `shutil`, `subprocess`, `sys`, `os`, `pathlib`, `venv` via
  `[sys.executable, "-m", "venv", env_dir]`.
- Venv Python: `env_dir / ("Scripts" if os.name == "nt" else "bin") / "python"`.
- Repo root: `Path(__file__).resolve().parents[1]` (probe lives in `.scratch/`).
- `pip install .` is run on the **copy** (`pip install <copy>`), never in the checkout.
- For `pip install .`, the copy also gets a dummy root folder `copy / "extra"` holding one
  `.py` file. With that folder present, setuptools auto-discovery fails unless
  `py-modules = ["server"]` is set, so the probe shows the setting is needed.
- For `pip install .`, the import runs with `cwd` = a separate empty folder
  (`tmp_path / "outside"`), so Python cannot find the copied `server.py` and must use the
  installed module.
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
- `pip install .`:
  ```
  (copy / "extra").mkdir(); write (copy / "extra" / "extra.py")
  outside = tmp_path / "outside"; outside.mkdir()
  install_and_count(tmp_path, [str(copy)], import_cwd=outside) == 80
  ```
- requirements: `install_and_count(tmp_path, ["-r", str(copy / "requirements.txt")], import_cwd=copy) == 80`
  (the import runs inside the copy, where `server.py` sits).

## DATA

- `install_and_count` returns the tool count as `int`; each test asserts `== 80`.
- On subprocess failure, `CalledProcessError` surfaces pip / import output in the test report.

## TDD order

1. Write the probe, run it → expected failures:
   - `pip install <copy>` fails because the backend `setuptools.backends._legacy:_Backend`
     can't be imported.
   - requirements install: import error on `mcp.server.fastmcp` (mcp 2.x installed).
2. Edit `requirements.txt` and `pyproject.toml`.
3. Rerun → both tests pass with 80 tools.
4. Delete `.scratch/test_probe_issue2_install.py` (`delete_this_file`).
5. Commit `requirements.txt` and `pyproject.toml` with message
   `fix: pin mcp below 2.x, use setuptools.build_meta and declare server module`.

If the probe can't run (pytest or network missing), skip it and continue with the edits
and the commit — this is not a block.
If the probe runs and still fails after the edits for a reason other than network, write one
line to `pr_info/.blocked.txt` and stop.

## TESTS

- Test files to write or change in the repository: none (scratch probe only, deleted after the step).
- Slow / integration tests exercising this step: the scratch probe above (network, fresh venvs):
  `test_pip_install_dot_lists_80_tools` and `test_requirements_install_lists_80_tools`.
