# Step 1: run each query on a temporary copy of the extract

Read `pr_info/steps/summary.md` first.

## LLM prompt

> Implement step 1 of `pr_info/steps/summary.md` as described in `pr_info/steps/step_1.md`: write the
> fixture and the two tests first and confirm they fail. Then make `tableau_query_hyper` open the Hyper
> connection on a copy of the `.hyper` in a fresh temporary directory. Change nothing else in
> `server.py`. Never read `server.py` whole; use line ranges around `tableau_query_hyper`.

## WHERE

- `tests/conftest.py`: new fixture `credit_limit_hyper`
- `tests/test_server.py`: new helper `_query`, constants, two tests
- `server.py`: function `tableau_query_hyper` (around line 2316)

## WHAT

### Tests first

`tests/conftest.py` (add `from tableauhyperapi import Connection, CreateMode`):

```python
@pytest.fixture
def credit_limit_hyper(tmp_path: Path) -> Path:
    """A .hyper with table "public"."t" whose column "Credit Limit" holds 1 to 50."""
    path = tmp_path / "credit.hyper"
    values = ", ".join(f"({n})" for n in range(1, 51))
    with (
        server._get_hyper_process() as hyper,
        Connection(hyper.endpoint, str(path), CreateMode.CREATE) as connection,
    ):
        connection.execute_command('CREATE TABLE "public"."t" ("Credit Limit" INTEGER)')
        connection.execute_command(f'INSERT INTO "public"."t" VALUES {values}')
    return path
```

`tests/test_server.py`:

```python
DELETE_SQL = 'DELETE FROM "public"."t" WHERE "Credit Limit" > 10'
COUNT_SQL = 'SELECT COUNT(*) FROM "public"."t"'

def _query(path: Path, sql: str, limit: int = 100) -> str:
    result: str = asyncio.run(
        server.tableau_query_hyper(
            server.HyperQueryInput(filepath=str(path), sql=sql, limit=limit)
        )
    )
    return result

def test_query_hyper_does_not_change_the_hyper_file(credit_limit_hyper: Path) -> None:
    original = credit_limit_hyper.read_bytes()
    assert _query(credit_limit_hyper, DELETE_SQL) == "Query returned 0 rows."
    assert credit_limit_hyper.read_bytes() == original
    with (
        server._get_hyper_process() as hyper,
        Connection(hyper.endpoint, str(credit_limit_hyper)) as connection,
    ):
        assert connection.execute_scalar_query(COUNT_SQL) == 50

def test_query_hyper_does_not_change_the_twbx_extract(credit_limit_hyper: Path, tmp_path: Path) -> None:
    twbx = tmp_path / "credit.twbx"
    with zipfile.ZipFile(twbx, "w") as archive:
        archive.write(credit_limit_hyper, "Data/Extracts/credit.hyper")
    _query(twbx, DELETE_SQL)
    assert "| 50 |" in _query(twbx, COUNT_SQL)
```

Both fail on the current code: `DELETE_SQL` contains "Limit", so no LIMIT is appended and the `DELETE`
runs on the original file or the cached extract.

The `.hyper` test also pins the message for a write statement, so it fails if the tool returns
`Error ...` (for example before the copy is made or while the temp folder is deleted). If the `DELETE`
returns `Error ...` instead of "Query returned 0 rows." after the implementation, write one line to
`pr_info/.blocked.txt` and stop.

### Implementation

In `tableau_query_hyper`, replace only the two `with` lines:

```python
        with _get_hyper_process() as hyper:
            with Connection(endpoint=hyper.endpoint, database=hyper_path) as conn:
```

with:

```python
        with tempfile.TemporaryDirectory() as tmpdir, _get_hyper_process() as hyper:
            query_path = shutil.copy(hyper_path, tmpdir)
            with Connection(endpoint=hyper.endpoint, database=query_path) as conn:
```

The indentation of the function body stays the same. `tempfile` and `shutil` are already imported.

## HOW

- Python closes the context managers right to left: first the connection, then the Hyper process, then
  the temp folder. The copy is released before it is deleted (Windows file locks).
- `_resolve_hyper_path` and `_hyper_extract_cache` stay unchanged. The copy is never stored in the cache.

## ALGORITHM

```
hyper_path = _resolve_hyper_path(filepath)        # original .hyper or cached .twbx extract
open temp dir; start Hyper process
query_path = copy hyper_path into temp dir
connect to query_path; run sql; format rows      # unchanged
on exit: close connection -> stop process -> delete temp dir
```

## DATA

`shutil.copy(src, dir)` returns the destination path (`str`). The tool's return value (Markdown text
or `Error ...` text) is unchanged.

## TESTS

- Write: `tests/conftest.py` (fixture), `tests/test_server.py` (two tests above).
- Slow / integration tests: none (the project defines no markers; the Hyper tests run in the normal
  suite).
- Run the whole `tests/` folder; the existing `test_query_hyper` must still pass.
