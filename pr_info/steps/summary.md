# Summary: Fix installation (build backend and mcp version) — issue #2

## Problem

- `pip install .` fails: `pyproject.toml` names the build backend
  `setuptools.backends._legacy:_Backend`, which does not exist.
- `mcp>=1.0.0` now resolves to mcp 2.x, which no longer has `mcp.server.fastmcp`.
  `server.py` line 64 (`from mcp.server.fastmcp import FastMCP`) then fails on import.
  This affects both `pip install .` and `pip install -r requirements.txt`.

## Architectural / design changes

None to the runtime design. `server.py` is unchanged: same `FastMCP` instance, same 80 tools,
same stdio transport. The change is packaging metadata only:

| Aspect | Before | After |
|---|---|---|
| Build backend | `setuptools.backends._legacy:_Backend` (missing) | `setuptools.build_meta` (standard) |
| mcp dependency | `mcp>=1.0.0` (resolves to 2.x) | `mcp>=1.0.0,<2` (newest 1.x) |
| Packaged modules | setuptools auto-discovery (may miss `server.py` next to other root folders) | explicit `[tool.setuptools] py-modules = ["server"]` |

Decisions from the issue:
- Keep the lower bound `mcp>=1.0.0`.
- No migration to mcp 2.x.
- Python 3.10 support is kept (`requires-python = ">=3.10"` unchanged; `setuptools>=68`
  and `py-modules` both support it).

## Files modified

- `pyproject.toml` — build backend, mcp upper bound, `[tool.setuptools]` table
- `requirements.txt` — mcp upper bound

## Files created

None committed. Each step writes a temporary scratch probe under `.scratch/` (gitignored)
and deletes it when the step is done.

## Constraints (fork only)

- Change only the two files above: no reformatting, renaming or other cleanup.
- Leave `mcp-coder.toml` as it is; don't mention mcp-coder in code or comments.
- No test files are added to the repository; verification is a scratch probe only.
- Never run `pip install .` in the checkout itself: the probe copies files to a temp folder.
- If the probe can't run (e.g. no network), skip it and continue — this is not a block.

## Steps

1. `step_1.md` — pin `mcp>=1.0.0,<2` in `requirements.txt` and `pyproject.toml`;
   probe: `pip install -r requirements.txt` in a fresh venv, then `import server` lists 80 tools.
2. `step_2.md` — fix the build backend and add `py-modules = ["server"]`;
   probe: `pip install .` from a copy in a fresh venv, import from outside the copy lists 80 tools.

## Shared probe design (used by both steps)

One helper, one test per step:

```python
def install_and_count(tmp_path, pip_args, import_cwd) -> int:
    # fresh venv with the current Python (stdlib venv), pip install <pip_args>,
    # then run `import server` in import_cwd and return the number of tools
```

Tool count: `len(asyncio.run(server.mcp.list_tools()))`, expected `80`.
