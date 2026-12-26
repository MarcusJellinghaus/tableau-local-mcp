# Summary: Logging with `--log-level` and `--log-file` (#86)

## Goal

Problems in a running server can be traced, without sensitive data in the log. This issue adds
the two options, the logging setup, one start line, and makes the `mcp` library's own log lines
appear exactly once. The line per tool call comes later with #88.

## Architectural / design changes

- **Logging setup in `main()`** (`server.py`): `setup_logging` from `mcp_coder_utils.log_utils`
  is called after the arguments and `--project-dir` are checked, so a failed start creates no log
  file.
  - Default: plain text on stderr only. No file is written.
  - `--log-file <path>`: JSON lines, appended, never rotated; nothing goes to stderr.
  - `--log-level`: argparse checks it (`type=str.upper`, `choices`), so lower case is accepted and
    a wrong value is a usage error. `setup_logging` alone would accept other names.
  - A log file that can't be opened (`OSError`) is a usage error through `parser.error`, like a
    bad `--project-dir`.
- **One start line** at INFO: version (`importlib.metadata`), project folder, SQL queries on/off,
  log level, log file (or `stderr`).
- **No duplicate records** (`app.py`): `FastMCP(...)` calls `logging.basicConfig`, which adds a
  `RichHandler` to the root logger unless the root logger already has a handler. A
  `logging.NullHandler()` added to the root logger before `FastMCP(...)` keeps it from doing so.
- **Tool parameters are never logged** by this server for well-formed calls, at any level. No
  `log_function_call` on the tools. Known limit, accepted and documented: the `mcp` library logs
  the content of malformed requests. Hyper's own `hyperd.log` in its temp folder is outside this
  rule.
- **Write exception**: `--log-file` may point outside `--project-dir`. The operator sets it, not
  the LLM. README and the architecture doc state this exception.
- No new modules and no new dependencies (`mcp-coder-utils` is already one). The import rules are
  unchanged.

## Files

Created:

- `pr_info/steps/summary.md`, `pr_info/steps/step_1.md` … `step_3.md` (this plan)

Modified:

| File | Change | Step |
|---|---|---|
| `src/tableau_local_mcp/server.py` | `--log-level`, `--log-file`, `setup_logging`, start line | 1 |
| `tests/conftest.py` | autouse fixture that removes the handlers `setup_logging` added and restores the root level | 1 |
| `tests/test_server.py` | usage-error tests (step 1); subprocess tests (step 2) | 1, 2 |
| `tests/test_mcp_client.py` | no-sensitive-data test through a client session | 1 |
| `src/tableau_local_mcp/app.py` | `NullHandler` on the root logger before `FastMCP(...)` | 2 |
| `README.md` | Configuration: logging options, write exception, parameter rule and its limit | 3 |
| `docs/architecture/architecture.md` | Rules: write exception, parameter rule and its limit | 3 |

## Steps

1. `--log-level`, `--log-file`, logging setup and start line ([step_1.md](./step_1.md))
2. Each record once: `NullHandler` before `FastMCP(...)` ([step_2.md](./step_2.md))
3. Docs: README and architecture ([step_3.md](./step_3.md))
