# Summary — #5 Add a start command and simplify the installation section

## Goal

After `pip install .`, the server starts with the command `tableau-local-mcp`. Clients no longer need
the absolute path to `server.py` plus the path to the environment's Python. `python server.py` keeps working.

## Architectural / design changes

- **Entry point:** the start call moves out of the `__main__` guard into `main() -> None` at the end of
  `server.py`. The guard calls `main()`, so `python server.py` is unchanged.
- **Console script:** `pyproject.toml` gets `[project.scripts] tableau-local-mcp = "server:main"`. pip
  creates the command at install time. It builds on `py-modules = ["server"]` from #2, which makes sure
  the installed package contains `server.py`.
- **Docs:** the README's install path becomes `pip install .` → `tableau-local-mcp`. The checkout route
  (`pip install -r requirements.txt` → `python server.py`) stays documented as one line.
- Nothing else changes: module name `server`, the 80 tools, dependencies, Python ≥ 3.10 support, the
  upstream URLs in `pyproject.toml` and the clone URL in the README all stay.
  `docs/architecture/architecture.md` needs no update: it doesn't describe how the server is started.

## Files modified

| File | Change |
|------|--------|
| `server.py` | last lines only: `main()` + `if __name__ == "__main__": main()` |
| `pyproject.toml` | add `[project.scripts]` |
| `README.md` | Installation steps 3–4, Claude Desktop example and tip |

No files or folders are created in the repository. The only extra file is a temporary scratch probe
under `.scratch/` in step 1, deleted before the commit.

## Constraints (fork only)

- Change only the three files above: no reformatting, renaming or other cleanup.
- README stays repository-neutral: no repository URL, no fork name. Nothing in code, comments or the
  README mentions mcp-coder.
- Keep Python 3.10 support.
- No test files are added. The behaviour is checked with a scratch probe that works on a copy in a
  temporary folder. `pip install .` is never run in the checkout itself.

## Steps

1. `step_1.md` — start command: `main()` in `server.py`, `[project.scripts]` in `pyproject.toml`, verified by a scratch probe.
2. `step_2.md` — README: Installation and Configuration sections.
