# Step 1: `--log-level`, `--log-file`, logging setup and start line

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_1.md`) of issue
#86. Write the tests first, then the code. One commit: tests, code, all checks passing.

## WHERE

- `src/tableau_local_mcp/server.py` (change `main()`)
- `tests/conftest.py` (new autouse fixture)
- `tests/test_server.py` (three usage-error tests)
- `tests/test_mcp_client.py` (one no-sensitive-data test)

## WHAT

`server.py`:

```python
import logging
from importlib.metadata import version

from mcp_coder_utils.log_utils import setup_logging

logger = logging.getLogger(__name__)

_LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")


def main(argv: list[str] | None = None) -> None:  # signature unchanged
```

New arguments:

```python
parser.add_argument(
    "--log-level",
    type=str.upper,
    choices=_LOG_LEVELS,
    default="INFO",
    help="Logging level (default: INFO).",
)
parser.add_argument(
    "--log-file",
    help=(
        "Write the log to this file as JSON lines (appended) instead of stderr. "
        "Relative to the current folder; may lie outside --project-dir."
    ),
)
```

Changed help text of `--project-dir` (the log file is the write exception):

```python
help=(
    "The project folder: the server reads and writes files only inside it, "
    "except the log file given by --log-file."
),
```

`tests/conftest.py`:

```python
@pytest.fixture(autouse=True)
def reset_logging() -> Iterator[None]:
    """Remove the handlers setup_logging added and restore the root level after each test."""
```

## HOW

- `main()` keeps its order and adds logging after the `--project-dir` check. `--log-file` is
  passed to `setup_logging` unchanged: no `expanduser` or `resolve`.
- No logging in the tools, no `log_function_call`.

## ALGORITHM

```
args = parser.parse_args(argv)                      # bad --log-level -> usage error (exit 2)
project_dir = resolve; if not a folder: parser.error(...)
try: setup_logging(args.log_level, args.log_file)
except OSError as exc: parser.error(f"--log-file cannot be opened: {args.log_file} ({exc})")
set state.context.project_dir; if args.allow_sql_queries: hyper.enable_query_tool()
logger.info("Starting tableau-local-mcp %s: project_dir=%s sql_queries=%s log_level=%s log_file=%s",
            version("tableau-local-mcp"), project_dir, "on"/"off", args.log_level, args.log_file or "stderr")
mcp.run(transport="stdio")
```

Fixture:

```
root = logging.getLogger(); level = root.level
yield
for handler in root.handlers[:]:
    if type(handler) in (logging.StreamHandler, logging.FileHandler):   # setup_logging's handlers
        root.removeHandler(handler); handler.close()
root.setLevel(level)
```

Use the exact-type check, not a before/after snapshot of the handlers. pytest adds a new
`LogCaptureHandler` (a `StreamHandler` subclass) in each test phase, so a snapshot taken at setup
would remove pytest's handler in teardown. Without the fixture, a `main()` test leaves a stderr
handler bound to pytest's closed capture stream behind for later tests.

## DATA

- `main()` returns `None`; a usage error raises `SystemExit` (code 2) and writes to stderr only.
- Start line (one INFO record), e.g.
  `Starting tableau-local-mcp 1.2.3: project_dir=C:\work sql_queries=off log_level=INFO log_file=stderr`

## TESTS

`tests/test_server.py`, next to the existing `main()` tests:

- `test_main_with_invalid_log_level_exits`: `--log-level verbose` → `SystemExit`,
  `captured.out == ""`, `"--log-level"` in `captured.err`.
- `test_main_with_unopenable_log_file_exits`: `--log-file <tmp_path>` (a folder) → `SystemExit`,
  `captured.out == ""`, `"--log-file"` in `captured.err`.
- `test_main_with_missing_project_dir_creates_no_log_file`: `--project-dir <tmp_path>/missing
  --log-file <tmp_path>/x.log` → `SystemExit`, and `<tmp_path>/x.log` does not exist afterwards
  (logging is set up only after the arguments and the project folder are checked).

`tests/test_mcp_client.py` (reuses `_call` and `_text`):

- `test_log_file_holds_no_tool_parameters(tmp_path, twb_path, credit_limit_hyper, monkeypatch)`:
  - `monkeypatch.setattr(app.mcp, "run", lambda **kwargs: None)`
  - `server.main(["--project-dir", str(tmp_path), "--allow-sql-queries", "--log-level", "debug",
    "--log-file", str(tmp_path / "server.log")])` (lower case shows it's accepted)
  - `_call("tableau_query_hyper", {"filepath": <hyper>, "sql": 'SELECT 1 AS "marker_sql_ok"'})`
  - `_call("tableau_query_hyper", {"filepath": <hyper>, "sql": 'SELECT * FROM "marker_missing_table"'})`
    (fails: the table doesn't exist)
  - `_call("tableau_modify_connection", {"filepath": str(twb_path), "username": "marker_user"})`
    (the minimal workbook has no connection; the username still passes through the `mcp` library)
  - Read the log file. Assert `"Starting tableau-local-mcp"` is in it, and so is
    `"CallToolRequest"` (proves the calls were logged, so the test can't pass on an empty log).
    Assert none of `marker_sql_ok`, `marker_missing_table`, `marker_user` is in it.

The existing `main()` tests in `tests/test_server.py` stay as they are; the autouse fixture cleans
up after them.

Slow or integration tests that exercise this step: `tests/test_mcp_client.py` and
`tests/test_server.py` (Hyper process for the query calls).
