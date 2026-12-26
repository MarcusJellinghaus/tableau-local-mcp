# Step 3: Docs: README and architecture

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_3.md`) of issue
#86. Steps 1 and 2 are done. Docs only. One commit.

## WHERE

- `README.md`, section "Configuration"
- `docs/architecture/architecture.md`, section "Rules"

## WHAT

`README.md`:

- The sentence "The server opens and writes files only inside the `--project-dir` folder." gets
  the exception: the log file from `--log-file`.
- New subsection `### Logging` after "SQL queries on extracts":
  - `--log-level` (DEBUG, INFO, WARNING, ERROR, CRITICAL; default INFO; lower case accepted).
  - Default: plain text on stderr, no file. `--log-file <path>`: JSON lines, appended, never
    rotated; then nothing goes to stderr. The path counts from the current folder and may lie
    outside `--project-dir`.
  - Example: `"args": ["--project-dir", "<folder>", "--log-level", "DEBUG", "--log-file", "<path>"]`
  - The log never holds the parameters of a well-formed tool call, at any level (they can hold
    SQL, usernames, server names, formulas). Known limit: the `mcp` library logs the content of
    malformed requests (non-object `arguments` at WARNING, a broken JSON line at ERROR). Hyper's
    own `hyperd.log` in its temp folder can contain SQL.

`docs/architecture/architecture.md`, Rules:

- "The server reads and writes only inside `--project-dir`; temp folders are the exception." →
  temp folders and the `--log-file` file are the exceptions.
- New rule: logging options. `--log-level` (DEBUG, INFO, WARNING, ERROR, CRITICAL; default
  INFO) and `--log-file`. Without `--log-file` the log is plain text on stderr; with it, JSON lines
  go to the file only. Nothing is ever written to stdout: it carries the MCP protocol.
- New rule: tool parameters are never logged, no `log_function_call` on the tools; the known limit
  of the `mcp` library as in the README; `hyperd.log` is outside the rule.

## HOW / ALGORITHM / DATA

None: text only.

## TESTS

None. Slow or integration tests that exercise this step: none.
