# Summary: Package and src layout (#7)

## Goal

Turn the single top-level module `server.py` into the installable package `tableau_local_mcp`
under `src/`. Make `pyproject.toml` the single source of dependencies (runtime and dev), and update
every install/start instruction to match. No behaviour change: the 80 tools, their schemas and the
tool snapshot stay as they are.

## Architectural / design changes

| Before | After |
|--------|-------|
| Top-level module `server.py`, installed via `py-modules = ["server"]` | Package `src/tableau_local_mcp/` found via `[tool.setuptools.packages.find] where = ["src"]` |
| Script `tableau-local-mcp = "server:main"` | Script `tableau-local-mcp = "tableau_local_mcp.__main__:main"`; `python -m tableau_local_mcp` also starts it |
| Static `version = "1.0.0"` | `dynamic = ["version"]` from setuptools_scm (`fallback_version = "0.0.0"` for builds without `.git`) |
| Runtime deps in `pyproject.toml` **and** `requirements.txt` | Runtime deps only in `pyproject.toml`; `requirements.txt` removed |
| Dev tools installed ad hoc (`pip install . pytest`, extra args in `mcp-coder.toml`) | `[project.optional-dependencies] dev = ["pytest", "pytest-json-report"]`, installed as `".[dev]"` everywhere |
| Tests import `server` because the checkout root is on `sys.path` | Tests import `from tableau_local_mcp import server`; `[tool.pytest.ini_options] pythonpath = ["src"]` |
| `requires-python = ">=3.10"` | `requires-python = ">=3.11"` |
| Project URLs point to upstream | Project URLs, clone URL point to the fork `MarcusJellinghaus/tableau-local-mcp` |

Package layout:

```
src/tableau_local_mcp/
├── __init__.py   # docstring only, does not import server
├── __main__.py   # from tableau_local_mcp.server import main; main() under __name__ guard
└── server.py     # moved unchanged (git mv), still defines main()
```

`server.py` keeps its own `main()` and `if __name__ == "__main__":` block. `__main__.py` only
re-exports and calls `main`, so the console script and `python -m` share one entry point.

## Files

Created:
- `src/tableau_local_mcp/__init__.py`
- `src/tableau_local_mcp/__main__.py`

Moved:
- `server.py` → `src/tableau_local_mcp/server.py` (content unchanged)

Modified:
- `pyproject.toml`
- `tests/conftest.py`, `tests/test_server.py`, `tests/test_tool_snapshot.py`,
  `tests/test_mcp_client.py`, `tests/test_round_trips.py` (import line only)
- `mcp-coder.toml`
- `.github/workflows/ci.yml`
- `README.md`
- `docs/architecture/architecture.md`
- `.claude/CLAUDE.md`

Removed:
- `requirements.txt`

Not changed: `LICENSE`, `.mcp*.json` (already set `PYTHONPATH` to `src`), `claude.bat`,
`claude.sh`, `tests/tool_snapshot.json`.

## Steps

1. Pure move of `server.py` with `git mv` (history stays traceable).
2. Package files, `pyproject.toml`, test imports; scratch probe for both start commands.
3. Install config: `mcp-coder.toml` setup step, `ci.yml` install step, remove `requirements.txt`.
4. Docs: `README.md`, `docs/architecture/architecture.md`, `.claude/CLAUDE.md`.

## Decisions (from the issue)

- Package name `tableau_local_mcp`, same as the command.
- Python 3.11 minimum.
- setuptools_scm stays; versions look like `0.1.devN+g<sha>` (no tags). Don't add a tag.
- `license = {text = "MIT"}` and `authors` stay as they are.
- Never set `UPDATE_TOOL_SNAPSHOT` and never regenerate `tests/tool_snapshot.json`: a snapshot
  diff means a behaviour change.
- The `mcp-coder.toml` setup step stays an argv step (no `python` built-in, no `uv.lock`).
- Start commands are checked with a scratch probe under `.scratch/`, not a committed test.
