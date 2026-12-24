# Step 3: Hyper tools see a changed `.twbx` extract

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_3.md`) for issue #19.
Step 1 must already be in place: `_mtime_ns` exists in `server.py`. If it doesn't, write one line to
`pr_info/.blocked.txt` and stop. Write the tests first, then the code. Change only the files listed
under WHERE. Don't reformat or rename unrelated code. `server.py` is over 9,000 lines: never read it
whole; use symbol listing, search and line ranges. The step is done when the project's checks pass.
It produces exactly one commit.

## WHERE

- `server.py`: the cache block (right after `_hyper_extract_cache`, around line 499) and
  `_resolve_hyper_path` (around line 519).
- `tests/conftest.py`: the `clear_workbook_cache` fixture.
- `tests/test_server.py`.

## WHAT

```python
# st_mtime_ns of each .twbx when its extract in _hyper_extract_cache was taken
_hyper_extract_mtime_cache: dict[str, int] = {}

def _resolve_hyper_path(filepath: str) -> str:  # signature unchanged
```

- Extend the docstring by one sentence: the extract is taken again when the `.twbx` changed on disk.
- `tableau_list_hyper_tables`, `tableau_describe_hyper_table` and `tableau_query_hyper` are not
  changed: they all call `_resolve_hyper_path`.
- The per-query copy in `tableau_query_hyper` stays.

## HOW

- Stat the `.twbx` after the existing `.hyper` early return and before opening the ZIP.
- The old temp folder is not removed (temp-folder clean-up is out of scope).

## ALGORITHM (`.twbx` branch of `_resolve_hyper_path`)

```
mtime = _mtime_ns(filepath)                                   # stat before extracting
if filepath in _hyper_extract_cache:
    cached = _hyper_extract_cache[filepath]
    if os.path.exists(cached) and _hyper_extract_mtime_cache[filepath] == mtime: return cached
... existing extraction into a new temp dir, unchanged ...
_hyper_extract_cache[filepath] = hyper_path; _hyper_extract_mtime_cache[filepath] = mtime
```

## DATA

- `_hyper_extract_mtime_cache[twbx_path] = st_mtime_ns: int`. Set together with
  `_hyper_extract_cache[twbx_path]`, so both always have the same keys.
- The return value is unchanged: the path of the extracted `.hyper`.

## TESTS

`tests/conftest.py`: `clear_workbook_cache` also clears `server._hyper_extract_cache` and
`server._hyper_extract_mtime_cache` before and after each test.

`tests/test_server.py`, new test `test_query_hyper_sees_changed_twbx_extract(credit_limit_hyper, tmp_path)`:

1. Build `credit.twbx` with `credit_limit_hyper` as `Data/Extracts/credit.hyper`, as the existing
   twbx test does.
2. Check `"| 50 |" in _query(twbx, COUNT_SQL)`.
3. Build `small.hyper` inline (table `"public"."t"`, column `"Credit Limit"`, values 1 to 10), using
   the same pattern as `test_query_hyper`.
4. Zip it as `Data/Extracts/credit.hyper` into `new.twbx`, then
   `_external_write(twbx, new_twbx.read_bytes())`.
5. Check `"| 10 |" in _query(twbx, COUNT_SQL)`.

The existing `test_query_hyper_does_not_change_the_twbx_extract` stays green.

Slow or integration tests: none (the Hyper tests run locally through the Hyper API, like the existing
ones).
