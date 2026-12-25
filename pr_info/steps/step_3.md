# Step 3: `--project-dir` at start-up

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_3.md` exactly: add
> `project_dir` to `ServerContext`, and make `main(argv=None)` in `server.py` require
> `--project-dir` (an existing folder), resolve it once and store it in `state.context`
> before `mcp.run`. Write the start-up tests first. No tool reads `project_dir` yet. One commit.

## WHERE

- `src/tableau_local_mcp/state.py`: field `project_dir`
- `src/tableau_local_mcp/server.py`: `main`
- `tests/conftest.py`: the autouse fixture sets the project folder
- `tests/test_server.py`: start-up tests

## WHAT

```python
# state.py, in ServerContext (first field)
project_dir: Path | None = None  # the folder every file must lie in; set once by main()

# server.py
def main(argv: list[str] | None = None) -> None:
    """Parse the command line, set the project folder and run the MCP server over stdio."""
```

`clear()` keeps `project_dir`; it empties the caches only.

## HOW

- `argparse.ArgumentParser(prog="tableau-local-mcp", ...)` with
  `add_argument("--project-dir", required=True, help=...)`. The help says that the server
  reads and writes files only inside this folder.
- argparse writes errors to stderr and exits with `SystemExit(2)`. Nothing goes to stdout,
  which carries the protocol.
- `server.py` imports `state` (`from tableau_local_mcp import state`). The layers in
  `.importlinter` already allow `server` → `state`.
- `__main__.py` is unchanged: `main()` reads `sys.argv`.
- `tests/conftest.py` autouse fixture (`clear_workbook_cache`, keep the name or rename it to
  `fresh_context`): takes `tmp_path`, calls `state.context.clear()` and sets
  `state.context.project_dir = tmp_path.resolve()`. Afterwards it clears again and resets
  `project_dir` to `None`.

## ALGORITHM

```
parser = ArgumentParser(...); parser.add_argument("--project-dir", required=True)
args = parser.parse_args(argv)
project_dir = Path(args.project_dir).expanduser().resolve()
if not project_dir.is_dir(): parser.error(f"--project-dir must be an existing folder: {args.project_dir}")
state.context.project_dir = project_dir
mcp.run(transport="stdio")
```

## DATA

`state.context.project_dir` is an absolute, resolved `Path`, or `None` before `main()` runs.

## TESTS

Write these first, in `tests/test_server.py`, calling `server.main(argv)` without a subprocess:

- `main([])` → `SystemExit`; `capsys` stdout is empty; stderr names `--project-dir`.
- `main(["--project-dir", str(tmp_path / "missing")])` → `SystemExit`; stdout empty; stderr
  says it must be an existing folder.
- A valid folder: `monkeypatch.setattr(server.mcp, "run", ...)` records the call. Create
  `tmp_path / "proj"`, `monkeypatch.chdir(tmp_path)` and set `state.context.project_dir = None`
  (the autouse fixture has set it to `tmp_path`). Run `main(["--project-dir", "./proj"])` →
  `state.context.project_dir == (tmp_path / "proj").resolve()` and `run` was called once with
  `transport="stdio"`. The test shows that `main()` stores the folder and resolves it.

Slow or integration tests: none.
