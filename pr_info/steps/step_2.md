# Step 2: named-connection labels through `_connection_label`

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_2.md` only. Step 1 is
> done. Use TDD: write the two reply tests below first and watch them fail, then implement.
> Keep the change minimal (KISS). Finish with the project's checks passing, then make exactly
> one commit.

## Precondition

`_connection_label` exists in `src/tableau_local_mcp/datasource_info.py`. If it doesn't,
write one line to `pr_info/.blocked.txt` and stop.

## WHERE

- `src/tableau_local_mcp/tools/workbook.py`: `_target_connection`
- `src/tableau_local_mcp/tools/custom_sql.py`: `_datasource_section`
- `tests/tools/test_workbook.py`
- `tests/tools/test_custom_sql.py`

## WHAT

No new functions. Two call sites switch from reading `caption` directly to
`_connection_label(nc)`.

## HOW

- `tools/workbook.py`: add `_connection_label` to the existing
  `from tableau_local_mcp.datasource_info import (...)` block. In `_target_connection`:
  ```python
  labels = ", ".join(_connection_label(n) or "?" for n in named if n is not None)
  ```
- `tools/custom_sql.py`: change the import to
  `from tableau_local_mcp.datasource_info import _connection_label, _real_connections`. In
  `_datasource_section`:
  ```python
  labels = {
      nc.get("name", ""): _connection_label(nc)
      for nc in ds.findall("connection/named-connections/named-connection")
  }
  ```

## ALGORITHM

None beyond the two one-line replacements above.

## DATA

- The refusal message keeps its format:
  `Datasource '<ds>' has several connections: <label>, <label>. ...`
- Custom SQL labels keep the `(<label>)` format.
- A hidden caption now shows as the connection's `name`.

## TESTS

`tests/tools/test_workbook.py`: `test_modify_connection_refusal_hides_secret_caption`.
- Build it like `test_modify_connection_refuses_several_named_connections`. The first
  named connection has `caption='Server=h;Pwd=marker'` and `name='textscan.1'`; the second is
  `excel.2` with no caption.
- Expect a `ToolFailure` matching `several connections: textscan.1, excel.2`, and `"marker"`
  not in its message.
- The workbook is unchanged.

`tests/tools/test_custom_sql.py`: `test_secret_caption_is_labelled_by_name`.
- XML: `_workbook(_federated(_named("pg.1", "Server=h;Pwd=marker", "initial-sql='SET ROLE a'")))`
- Expected reply: `f"Sales:\nInitial SQL (pg.1): 10 characters, {_HIDDEN}"`
- `"marker"` is not in the reply.

Slow or integration tests: none.
