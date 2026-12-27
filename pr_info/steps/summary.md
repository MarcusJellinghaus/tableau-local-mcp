# Summary: Output limit, read-only labels and description snapshot (#89)

## Goal

Tool replies and expected error messages get a known maximum size, and clients get complete
information about the tools: every tool carries all four MCP labels with true values, every
parameter has a description, and the texts clients see are guarded by a snapshot.

## Architectural / design changes

**1. One reply guard for every tool (`app.py`)**

- `TableauFastMCP.add_tool` already wraps every tool with `wrap_tool` (mcp-coder-utils). It now also
  passes:
  - `limit_text`: a `functools.partial` of `bound_text` (mcp-coder-utils) with the server's limits
    written as keyword arguments: `max_lines=1_000`, `max_chars=24_000`, `line_chars=4_000`, and a
    `hint`;
  - `max_error_chars=4_000`: a `ToolFailure` message is cut at its end; FastMCP adds its prefix
    `Error executing tool <name>: ` on top.
- The hint is one of two fixed sentences, chosen once per tool at registration from
  `annotations.readOnlyHint`:
  - read-only: `The reply was shortened; narrow the request if a parameter allows it.`
  - otherwise (also when labels are missing): `The call succeeded; only this reply was shortened.`
- `bound_text` keeps head and tail, drops the middle with a counted marker, and appends the hint as
  the last line whenever anything was cut. So the closing line of the list tools (`N of M shown,
  filter by …`) survives.
- Not limited, by design of the wrapper: unexpected exceptions and argument validation errors.
- The limits stay above the stopping point of the list tools in `reply_stop.py` (20,000 chars /
  900 lines), so that cut stays the normal path and this guard is the safety net.
- All limit values live in this server; the shared wrapper has no defaults.

**2. One label helper (`app.py`)**

- `tool_labels(*, read_only, destructive, idempotent, title=None) -> ToolAnnotations` always sets
  all four labels, `openWorldHint=False`. One line per tool keeps three tool modules under 600 lines.
- The 57 tools whose labels are missing or wrong switch to it; the 25 tools whose labels are already
  right stay untouched.

**3. Tests that guard the tool interface as clients see it**

- Labels: every tool has all four labels; `readOnlyHint` matches the `modifying_tools` fixture;
  `idempotentHint` matches a double call of every schema case.
- Descriptions: every parameter has one, and a second snapshot file (`tests/description_snapshot.json`)
  holds the server instructions, tool descriptions and parameter descriptions. It sits next to
  `tests/tool_snapshot.json` (interface: schemas and labels), so wording changes and interface changes
  show up in separate diffs. Both are regenerated with the existing `UPDATE_TOOL_SNAPSHOT=1`.

**4. `tableau_query_hyper` texts** point to SQL paging instead of a larger `limit`, since a reply
never shows more than 1,000 lines.

## Files

Created:

- `tests/test_tool_labels.py` — label tests (step 3)
- `tests/description_snapshot.json` — generated descriptions snapshot (step 5)

Modified:

- `src/tableau_local_mcp/app.py` — reply/error limit, hints (step 1); `tool_labels` (step 3)
- `src/tableau_local_mcp/tools/hyper.py` — reply count line, `limit` description (step 2); labels (step 3)
- `src/tableau_local_mcp/tools/*.py` — labels of 57 tools (step 3)
- `src/tableau_local_mcp/tools/worksheets_combo.py` — `datasource_name` description (step 4)
- `tests/test_tool_wrapper.py` — limit tests (step 1)
- `tests/test_server.py`, `tests/tools/test_hyper_compact.py` — new count line (step 2)
- `tests/tool_snapshot.json` — regenerated for the labels (step 3)
- `tests/test_tool_snapshot.py` — description tests, shared snapshot helper, docstring (steps 4, 5)
- `.large-files-allowlist` — entry for `tests/description_snapshot.json` (step 5)
- `docs/architecture/architecture.md` — reply limit (step 1), label helper (step 3)

## Steps

1. Reply limit, hints and error limit in `add_tool`, with tests and docs.
2. `tableau_query_hyper` texts and their tests.
3. `tool_labels`, labels of the 57 tools, label tests, `tests/tool_snapshot.json`, docs.
4. Missing parameter description and the test that every parameter has one.
5. Descriptions snapshot, allowlist entry, docstring of `tests/test_tool_snapshot.py`.
