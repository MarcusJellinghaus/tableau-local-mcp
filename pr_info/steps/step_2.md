# Step 2: Package files, `pyproject.toml`, test imports

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_2.md`.
> Make `tableau_local_mcp` an installable package: change the test imports first, then add
> `__init__.py`, `__main__.py` and the new `pyproject.toml`. The existing tests must pass with
> `tests/tool_snapshot.json` unchanged. Then check both start commands with the scratch probe
> described below, and delete the probe. Do not touch `src/tableau_local_mcp/server.py`.

## WHERE

- `tests/conftest.py`, `tests/test_server.py`, `tests/test_tool_snapshot.py`,
  `tests/test_mcp_client.py`, `tests/test_round_trips.py`: import line only
- new `src/tableau_local_mcp/__init__.py`
- new `src/tableau_local_mcp/__main__.py`
- `pyproject.toml`
- scratch only, not committed: `.scratch/test_probe_7_start.py`

## WHAT

### Tests (first)

In each of the five files, replace the line `import server` with
`from tableau_local_mcp import server`. Nothing else changes: all `server.` call sites stay. The
tests fail until the package and `pythonpath` exist.

### `src/tableau_local_mcp/__init__.py`

```python
"""MCP server that reads, modifies and queries local Tableau workbooks."""
```

Docstring only. No import of `server`.

### `src/tableau_local_mcp/__main__.py`

```python
"""Start the MCP server over stdio: `python -m tableau_local_mcp`."""

from tableau_local_mcp.server import main

if __name__ == "__main__":
    main()
```

`main` is imported here so the script entry `tableau_local_mcp.__main__:main` resolves.

### `pyproject.toml`

Keep `name`, `description`, `readme`, `license = {text = "MIT"}`, `authors`, `keywords`,
`dependencies` as they are. Changes:

```toml
[project]
name = "tableau-local-mcp"
dynamic = ["version"]                 # replaces version = "1.0.0"
...
requires-python = ">=3.11"
...
classifiers = [ ... ]                 # drop "Programming Language :: Python :: 3.10" only

[project.optional-dependencies]
dev = ["pytest", "pytest-json-report"]

[project.urls]
Homepage = "https://github.com/MarcusJellinghaus/tableau-local-mcp"
Repository = "https://github.com/MarcusJellinghaus/tableau-local-mcp"
Issues = "https://github.com/MarcusJellinghaus/tableau-local-mcp/issues"

[project.scripts]
tableau-local-mcp = "tableau_local_mcp.__main__:main"

[build-system]
requires = ["setuptools>=68.0", "setuptools-scm>=8", "wheel"]
build-backend = "setuptools.build_meta"

[tool.setuptools.packages.find]
where = ["src"]

[tool.setuptools_scm]
fallback_version = "0.0.0"

[tool.pytest.ini_options]
pythonpath = ["src"]
```

Remove `[tool.setuptools] py-modules = ["server"]`. No `version_file`. No other pytest options
(#8 adds them).

## HOW

- `pythonpath = ["src"]` lets pytest import the package from the checkout without an install.
- The console script and `python -m tableau_local_mcp` both end in `server.main()`, which runs
  `mcp.run(transport="stdio")`.
- `ci.yml` still runs `pip install . pytest` in this step; it keeps working because the tests now
  find the package through `pythonpath`. Step 3 switches it to `".[dev]"`.

## ALGORITHM (scratch probe `.scratch/test_probe_7_start.py`)

```
copy src/, pyproject.toml, README.md from the repo into tmp_path / "copy"   # no .git -> fallback_version
python -m venv tmp_path / "venv"; venv python -m pip install "<copy>[dev]"
for command in (venv script "tableau-local-mcp", [venv python, "-m", "tableau_local_mcp"]):
    async with stdio_client(StdioServerParameters(command=..., args=...)) as (read, write):
        async with ClientSession(read, write) as session: initialize(); tools = list_tools()
    assert len(tools.tools) == 80
```

- Script path: `venv/Scripts/tableau-local-mcp.exe` on Windows, `venv/bin/tableau-local-mcp`
  elsewhere; Python: `venv/Scripts/python.exe` or `venv/bin/python`.
- Client imports: `from mcp import ClientSession, StdioServerParameters`,
  `from mcp.client.stdio import stdio_client`.
- Parametrize the test over the two commands; build the venv once (module-scoped fixture with
  `tmp_path_factory`).
- Run with `run_pytest_check(extra_args=["-p", "no:cacheprovider", ".scratch/test_probe_7_start.py"], timeout_seconds=900)`.
  Building the fresh venv and downloading the dependencies (including the large `tableauhyperapi`
  wheel) can take longer than the default 300 s timeout.
- If the install in the fresh venv cannot run (for example no network for the build
  dependencies), write one line to `pr_info/.blocked.txt` and stop.
- Delete the probe file with `delete_this_file` once it passes. Never commit it.

## DATA

- `__main__.main` is `server.main`: `() -> None`.
- Probe result: 80 tools listed for each start command.

## TESTS

- Test files changed: the five `tests/*.py` files above (import line only).
- Full existing suite must pass, including `tests/test_tool_snapshot.py` against the unchanged
  `tests/tool_snapshot.json`. Never set `UPDATE_TOOL_SNAPSHOT`. If the snapshot test fails, write
  one line to `pr_info/.blocked.txt` and stop: a diff means a behaviour change.
- Slow / integration tests: `tests/test_mcp_client.py` (in-memory MCP client), plus the scratch
  probe (fresh venv, stdio client), which is not committed.
