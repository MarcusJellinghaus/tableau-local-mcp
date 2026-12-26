# Step 2 — Hyper's own file-access settings for `tableau_query_hyper`

## LLM prompt

> Read `pr_info/steps/summary.md` and issue #71 (Constraints, "Hyper settings"), then implement
> `pr_info/steps/step_2.md`: write the tests first, then the code, so they pass. One commit.

## Precondition

The installed `tableauhyperapi` is 0.0.27579 or later (`tableauhyperapi.impl.version`). If not,
write one line to `pr_info/.blocked.txt` and stop.

## WHERE

- `src/tableau_local_mcp/hyper_engine.py`
- `src/tableau_local_mcp/tools/hyper.py`
- `pyproject.toml`
- `tests/tools/test_hyper.py`

## WHAT

```python
def _get_hyper_process(parameters: dict[str, str] | None = None) -> HyperProcess:
    """... `parameters` are extra Hyper settings, added to `log_dir`."""
```

## HOW

- `_get_hyper_process`: `parameters={"log_dir": _hyper_log_dir, **(parameters or {})}`. Other
  callers stay unchanged.
- `tableau_query_hyper`:

  ```python
  with tempfile.TemporaryDirectory() as tmpdir, _get_hyper_process(
      {"external_file_blacklist": "*", "database_dir_whitelist": tmpdir}
  ) as hyper:
  ```

  `tmpdir` is passed unchanged. A comment says why: Hyper itself refuses files outside the copy's
  folder, a second layer behind `_check_sql`. A failed start already returns
  "Error executing query: ..." through the existing `except`.
- `pyproject.toml`: `"tableauhyperapi>=0.0.27579"`.

## ALGORITHM

None beyond the merge above.

## DATA

No new return values.

## TESTS

`tests/tools/test_hyper.py`:

- `test_engine_refuses_outside_files` — `monkeypatch.setattr(hyper_tools, "_check_sql", lambda sql: None)`,
  then run against `credit_limit_hyper`, parametrized:
  - `SELECT * FROM external('<csv>', COLUMNS => DESCRIPTOR(a text, b text), FORMAT => 'csv')`
  - `SELECT * FROM U&"\0065xternal"('<csv>', COLUMNS => DESCRIPTOR(a text, b text), FORMAT => 'csv')`
  - `COPY (SELECT 1 AS a) TO '<dir>/c.csv' WITH (FORMAT => 'csv')`
  - `COPY "public"."t" FROM '<csv>' WITH (FORMAT => 'csv')`
  - `CREATE DATABASE "<dir>/d.hyper"`
  - `ATTACH DATABASE "<session_credit_hyper>" AS o` (an existing file outside the project)

  Assert `"Error" in reply`, `"secret" not in reply`, and `outside_dir` still holds only `data.csv`.
  For the `COPY ... FROM` case also assert `"inaccessible" in reply`: `data.csv` does not fit
  table `t` (one INTEGER column), so a generic error would also appear without
  `external_file_blacklist`.
- `test_large_sort_still_works` —
  `SELECT x FROM generate_series(1, 100000) AS s(x) ORDER BY x DESC` with `limit=1`; the reply
  contains `100,000`.
- `test_failed_hyper_start_returns_error` — Hyper does not start with the settings, so the query
  must not run. `monkeypatch.setattr(hyper_tools, "_get_hyper_process", lambda parameters=None:
  real({**(parameters or {}), "no_such_setting": "1"}))`, where `real` is
  `hyper_engine._get_hyper_process` (an unknown setting stops Hyper from starting). Run
  `SELECT 42 AS answer` against `credit_limit_hyper`. Assert the reply starts with `"Error"` and
  does not contain `"# Query Results"` or `"| 42 |"`.

Existing query tests in `tests/test_server.py` and `tests/test_round_trips.py` keep passing (normal
SELECT through the settings).

Slow or integration tests: none.
