# Step 1: Reply limit, hints and error limit in `add_tool`

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_1.md`) only. Write the
tests first and see them fail, then implement. One commit: tests, implementation and docs.

## WHERE

- `src/tableau_local_mcp/app.py`
- `tests/test_tool_wrapper.py`
- `docs/architecture/architecture.md`

## WHAT

In `app.py`:

```python
from functools import partial
from mcp_coder_utils.text_limit import bound_text

_READ_HINT = "The reply was shortened; narrow the request if a parameter allows it."
_CHANGE_HINT = "The call succeeded; only this reply was shortened."
```

`TableauFastMCP.add_tool` (signature unchanged) builds the limit and passes it to `wrap_tool`.

## HOW

```python
hint = _READ_HINT if annotations is not None and annotations.readOnlyHint else _CHANGE_HINT
limit = partial(bound_text, max_lines=1_000, max_chars=24_000, line_chars=4_000, hint=hint)
wrapped = wrap_tool(
    fn, error_class=ToolError, name=name or fn.__name__,
    limit_text=limit, max_error_chars=4_000,
)
```

If mypy refuses the `partial` as `Callable[[str], str]`, use a lambda with the same keyword arguments.
Extend the `add_tool` docstring: replies over 1,000 lines / 24,000 chars / 4,000 chars per line are
cut by `bound_text`, which ends them with the hint chosen by `readOnlyHint`; `ToolFailure` messages
are cut at 4,000 chars; the limits stay above the stopping point in `reply_stop.py`.

## ALGORITHM

None beyond the snippet: `bound_text` does the cutting; the wrapper only applies `limit_text` to
`str` results of successful calls.

## DATA

A reply within limits is returned unchanged. A cut reply has at most 1,000 lines and 24,000 chars;
its last line is the hint. A cut error is `Error executing tool <name>: ` + 4,000 chars, ending in
` [message truncated: N chars]`.

## TESTS

Add to `tests/test_tool_wrapper.py` (reuse `_call`, `_text`; `_call(app.mcp, name, {"params": {...}})`
works for real tools; `fresh_context` makes `tmp_path` the project folder):

1. **Long `ToolFailure`**: add a tool `fails_long` to `_test_server` that raises
   `ToolFailure("x" * 10_000)`. Assert `isError`, the text starts with
   `Error executing tool fails_long: `, the part after that prefix is exactly 4,000 chars and ends
   with ` [message truncated: 10000 chars]`.
2. **Reading tool cut by characters**: write `BASE_TWB` (`schema_cases.schema_case`) with the
   `write_twb` fixture. Give `Profit Ratio` a 1,200-line formula through the unwrapped
   `calc_fields.tableau_modify_calculated_field` (`run_tool` fixture), e.g.
   `"\n".join(f"// line {i} " + "x" * 30 for i in range(1_200)) + "\nSUM([Amount])"`.
   Call `tableau_list_calculated_fields` through `_call` with `name="Profit Ratio"` (without
   `name` it lists only field names, so the formula would not appear); its reply shows the whole
   1,200-line formula (about 43,000 chars). Assert: not `isError`, `len(text) <= 24_000`, the
   text holds `chars omitted`, and its last line is `_READ_HINT`.
3. **Changing tool**: same setup, then call `tableau_modify_calculated_field` through `_call` with
   `new_formula="SUM([Amount])"`; its reply shows the long old formula. Assert
   `len(text) <= 24_000` and the last line is `_CHANGE_HINT`.
4. **`tableau_query_hyper` cut by lines**: `hyper.enable_query_tool()`, `credit_limit_hyper`
   fixture, `sql="SELECT generate_series(1, 5000) AS n"`, `limit=5000`. Assert not `isError`,
   at most 1,000 lines, the text holds `lines /` (the omitted marker), the last line is
   `_READ_HINT`, and the line before it is the count line starting with `5000 rows`.

Update the module docstring of `tests/test_tool_wrapper.py`: the wrapper also limits replies and
error messages.

Run the whole suite: no existing test may depend on an unlimited reply through the server.

Slow or integration tests: none (the project registers no markers); test 4 starts a local Hyper
process, as the other Hyper tests do.

## Docs

`docs/architecture/architecture.md`, `app.py` bullet: add one or two sentences — `add_tool` passes
`limit_text` (`bound_text`: 1,000 lines, 24,000 chars, 4,000 per line, hint chosen by
`readOnlyHint`) and `max_error_chars=4_000`; unexpected exceptions and validation errors are not
limited. Add a rule line: the reply limit is a safety net behind the stopping point of
`reply_stop.py`.
