# Step 16: Architecture and README

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_16.md`):
update `docs/architecture/architecture.md` and the README's logging section to the new
error handling and the log line per tool call. Docs only. One commit.

## WHERE

- `docs/architecture/architecture.md`
- `README.md` (section "Logging", ~line 243)

## WHAT

`docs/architecture/architecture.md`:

- `app.py` bullet: `add_tool` also wraps every tool with `wrap_tool` (mcp-coder-utils):
  `ToolFailure` becomes FastMCP's `ToolError`, so the client gets `isError: true`; one
  log line per call. `app.py` is the only module that imports `ToolError`.
- Data flow, `_check_path` bullet: "A refused path returns `Error ...` text" → "raises
  `ToolFailure` naming the project folder".
- Data flow: a file that can't be read (broken XML, entity expansion, broken or
  encrypted `.twbx`, I/O error) raises `ToolFailure` naming the path as the caller gave
  it (`_UNREADABLE`, `_unreadable`); Hyper errors name the given file and extract, never
  the temp path (`_hyper_failure`); a save error raises `ToolFailure` and keeps the edits.
- Rules: "Tools return text. Errors are returned as `Error ...` text, not raised." →
  "Tools return text on success. Every expected failure raises `ToolFailure` with a
  message without an `Error:` prefix; no `except Exception` turns exceptions into text.
  Unexpected exceptions propagate and are logged by the wrapper. A reply that reports
  the requested state already in place, a note, or an empty list is not an error."
- Logging rule: add "The wrapper logs one line per tool call: name, duration, outcome
  and exception type name; never parameters or the message. Argument validation errors
  get no line."

`README.md`, section "Logging": one sentence after the paragraph on parameters: every
tool call gets one line with the tool name, duration, outcome and exception type, never
its parameters or error message; and failed calls reach the client as errors
(`isError`).

## HOW

Keep the existing wording style; short sentences.

## ALGORITHM

None.

## DATA

None.

## TESTS

None (docs only). `tests/test_tool_failures.py` already enforces the rule the docs
describe.

Slow or integration tests: none.
