# Step 2: Each record once: `NullHandler` before `FastMCP(...)`

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_2.md`) of issue
#86. Step 1 is done. Write the tests first and see the first one fail (the start line appears
twice on stderr), then change `app.py`. One commit: tests, code, all checks passing.

## WHERE

- `src/tableau_local_mcp/app.py`
- `tests/test_server.py` (two subprocess tests, one helper)

## WHAT

`app.py`:

```python
import logging

from mcp.server.fastmcp import FastMCP

# FastMCP(...) calls logging.basicConfig, which adds a RichHandler to the root logger unless
# the root logger has a handler already. Without this NullHandler every record appears twice
# on stderr, and with --log-file stderr still gets every record.
logging.getLogger().addHandler(logging.NullHandler())

mcp = FastMCP("tableau_local_mcp")
```

`tests/test_server.py`:

```python
def _run_server(project_dir: Path, *extra_args: str) -> str:
    """Start the server in a subprocess with stdin closed, so it exits at once; return stderr."""
```

## HOW

- The `NullHandler` line goes before `FastMCP(...)`; nothing else in `app.py` changes.
- The tests run in a subprocess: under pytest the root logger already has pytest's handler when
  `app.py` is imported, so `basicConfig` does nothing there and an in-process test would miss the
  bug.

## ALGORITHM

```
result = subprocess.run(
    [sys.executable, "-m", "tableau_local_mcp", "--project-dir", str(project_dir), *extra_args],
    stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60, check=False,
    env={**os.environ, "COLUMNS": "200"},   # wide console: Rich doesn't wrap the start line
)
return result.stderr
```

The subprocess call takes no untrusted input; suppress the subprocess security warning inline
with that reason.

Precondition: the server exits once stdin is closed. If `_run_server` hits the timeout, write one
line to `pr_info/.blocked.txt` and stop.

## DATA

`_run_server` returns the subprocess's stderr as `str`.

## TESTS

`tests/test_server.py`:

- `test_server_logs_each_record_once_to_stderr(tmp_path)`:
  `_run_server(tmp_path).count("Starting tableau-local-mcp") == 1`. Fails before the `app.py`
  change (count 2).
- `test_server_with_log_file_logs_nothing_to_stderr(tmp_path)`: log file
  `tmp_path / "server.log"`; `"Starting tableau-local-mcp"` is not in
  `_run_server(tmp_path, "--log-file", str(log_file))`, and it is in the log file.

Slow or integration tests that exercise this step: `tests/test_server.py` (subprocess tests).
