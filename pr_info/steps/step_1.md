# Step 1: Pin mcp below 2.x

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_1.md`).
> Implement step 1 only: pin `mcp>=1.0.0,<2` in `requirements.txt` and `pyproject.toml`.
> First write the scratch probe described below and run it to see it fail, then make the
> two one-line edits, rerun the probe until it passes, delete the probe, and commit
> only `requirements.txt` and `pyproject.toml`. Change nothing else in those files.

## WHERE

- `requirements.txt` — line 1
- `pyproject.toml` — `dependencies` list in `[project]`
- Probe (not committed): `.scratch/test_probe_issue2_requirements.py`

## WHAT

Edits (exact text, nothing else changes):

- `requirements.txt`: `mcp>=1.0.0` → `mcp>=1.0.0,<2`
- `pyproject.toml`: `"mcp>=1.0.0",` → `"mcp>=1.0.0,<2",`

Probe functions:

```python
FILES = ["pyproject.toml", "requirements.txt", "README.md", "LICENSE", "server.py"]

def install_and_count(tmp_path: Path, pip_args: list[str], import_cwd: Path) -> int: ...
def test_requirements_install_lists_80_tools(tmp_path: Path) -> None: ...
```

## HOW

- Probe uses only stdlib: `shutil`, `subprocess`, `sys`, `os`, `pathlib`, `venv` via
  `[sys.executable, "-m", "venv", env_dir]`.
- Venv Python: `env_dir / ("Scripts" if os.name == "nt" else "bin") / "python"`.
- Repo root: `Path(__file__).resolve().parents[1]` (probe lives in `.scratch/`).
- Run: `run_pytest_check(extra_args=["-p", "no:cacheprovider", ".scratch/test_probe_issue2_requirements.py"], timeout_seconds=900)`.

## ALGORITHM

```
copy = tmp_path / "copy"; copy FILES from repo root into copy
env = tmp_path / "env"; create venv with sys.executable
run env_python -m pip install <pip_args>          (check=True)
out = run env_python -c "import asyncio, server; print(len(asyncio.run(server.mcp.list_tools())))"
      with cwd=import_cwd                         (check=True, capture stdout)
return int(out.strip())
```

Test: `install_and_count(tmp_path, ["-r", str(copy / "requirements.txt")], import_cwd=copy) == 80`
(the import runs inside the copy, where `server.py` sits).

## DATA

- `install_and_count` returns the tool count as `int`; the test asserts `== 80`.
- On subprocess failure, `CalledProcessError` surfaces pip / import output in the test report.

## TDD order

1. Write the probe, run it → expected failure: import error on `mcp.server.fastmcp`
   (mcp 2.x installed).
2. Edit both files.
3. Rerun → passes with 80 tools.
4. Delete `.scratch/test_probe_issue2_requirements.py` (`delete_this_file`).
5. Commit `requirements.txt` and `pyproject.toml` with message
   `fix: pin mcp below 2.x`.

If the probe can't run (pytest or network missing), skip it and continue with the edits
and the commit — this is not a block.
If the probe runs and still fails after the edits for a reason other than network, write one
line to `pr_info/.blocked.txt` and stop.

## TESTS

- Test files to write or change in the repository: none (scratch probe only, deleted after the step).
- Slow / integration tests exercising this step: the scratch probe above (network, fresh venv).
