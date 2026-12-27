# Step 2: `_extract_bytes` — build a `.hyper` file and return its bytes

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_2.md` only.
> Write the tests first, then the code. Run the project's checks and the tests, then commit
> tests and code in one commit.

## WHERE

- `src/tableau_local_mcp/hyper_engine.py`
- `tests/test_hyper_engine.py`

## WHAT

```python
def _extract_bytes(
    given: str,
    names: list[str],
    types: list[str],
    rows: list[tuple[str | float | date | None, ...]],
) -> bytes:
    """Return the bytes of a new .hyper file with the rows in table "Extract"."Extract".

    `given` is the target workbook as the caller wrote it; the failure names it.

    Raises:
        ToolFailure: If Hyper fails while building the file; the message holds no path.
    """
```

## HOW

- New imports from `tableauhyperapi`: `Connection`, `CreateMode`, `Inserter`, `Nullability`,
  `SqlType`, `TableDefinition`, `TableName`. `from datetime import date` for the type hint.
- Start Hyper only through `_get_hyper_process()` (telemetry off, log folder); its own
  start failure stays as it is.
- Per call one folder: `tempfile.TemporaryDirectory(dir=_server_temp_dir(),
  ignore_cleanup_errors=True)`, so a partial `.hyper` is deleted also after an error.
- Don't use `_hyper_failure`: it says "could not read" and Hyper's text contains the
  temporary path.
- Catch only `HyperException`. A `ValueError` from `Inserter` means a wrong Python type,
  i.e. a bug in `_typed_rows`, and is not caught.

## ALGORITHM

```text
sql = {"date": SqlType.date(), "real": SqlType.double(), "string": SqlType.text()}
columns = [Column(n, sql[t], NULLABLE, collation="en_GB" if t == "string" else None) ...]
with TemporaryDirectory(dir=_server_temp_dir(), ignore_cleanup_errors=True) as folder:
    path = os.path.join(folder, "extract.hyper")
    try: with _get_hyper_process() as hyper, Connection(hyper.endpoint, path, CREATE_AND_REPLACE) as conn:
             create schema "Extract"; create table TableDefinition(TableName("Extract","Extract"), columns)
             with Inserter(conn, table) as ins: ins.add_rows(rows); ins.execute()
    except HyperException: raise ToolFailure(f"Could not build the extract for '{given}'; nothing was written.") from None
    return Path(path).read_bytes()                 # after the connection is closed
```

## DATA

Returns the `.hyper` file's bytes. Table `"Extract"."Extract"`, one nullable column per name,
in the given order: `DATE`, `TEXT` collated `en_GB`, `DOUBLE`.

## TESTS

Write in `tests/test_hyper_engine.py`:

- Build bytes for three columns (date, text, real) with values and `None`s, write them to
  `tmp_path / "x.hyper"`, open them with a `HyperProcess`/`Connection`: the table
  `"Extract"."Extract"` exists, the column names and SQL types are as given, the text
  column's collation is `en_GB`, every column is nullable, the rows come back equal
  (`None` as NULL).
- No rows: the table exists with 0 rows.
- Special column names (`Größe €`, `Size [cm]`, `a,b`, `R&D 'x' "y"`) come back unchanged.
- A failed build: monkeypatch `hyper_engine.Inserter` with a stand-in whose use raises
  `HyperException` with a message that contains the temporary folder. The `ToolFailure`
  message equals `Could not build the extract for 'new.twbx'; nothing was written.` and
  contains no part of `_server_temp_dir()`. Afterwards `_server_temp_dir()` holds no
  folder besides those it held before. `_get_hyper_process` creates `logs` on first use,
  so the "before" set always counts `logs` as present
  (`before = set(os.listdir(_server_temp_dir())) | {"logs"}`) and the after-set must be a
  subset of it. The result then doesn't depend on test order within an xdist worker.

Slow or integration tests: these tests start Hyper, as `tests/test_hyper_engine.py` and
`tests/tools/test_hyper*.py` already do.
