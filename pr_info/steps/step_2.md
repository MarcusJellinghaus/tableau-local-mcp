# Step 2: tableau_list_hyper_tables lists every extract

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_2.md`. Step 1 is done:
> `_extract_names`, `_datasource_labels`, `_extract_label` and
> `_resolve_hyper_path(filepath, extract_name)` exist in `hyper_engine.py`, and `make_twbx` in
> `tests/conftest.py`. Write the tests
> first, then the code, and make all checks pass. Produce one commit.

## WHERE

- `src/tableau_local_mcp/tools/hyper.py`
- `tests/conftest.py`
- `tests/tools/test_hyper.py`
- `tests/test_mcp_client.py`, only if the size test fails

## WHAT

```python
def _table_lines(conn: Connection) -> tuple[list[str], int]:
    """Today's "## Schema" and table lines for one file, and its table count."""

async def tableau_list_hyper_tables(params: HyperFileInput) -> str: ...  # same signature
```

## HOW

- Import `_extract_names`, `_datasource_labels` and `_extract_label` from `hyper_engine`, plus
  `HyperException` from `tableauhyperapi`.
- Move the existing schema/table loop into `_table_lines` unchanged. The one-extract reply must
  stay byte-identical.
- Correct the texts:
  - `HyperFileInput.filepath`: drop "the .hyper inside will be found automatically" and say
    that every extract of a `.twbx` is listed.
  - The docstring of `tableau_list_hyper_tables`: with several extracts, the tables are grouped
    by file, and each heading shows the entry name to pass as `extract_name` and its
    datasources.

## ALGORITHM

```
names = _extract_names(params.filepath)
if len(names) > 1: labels = _datasource_labels(params.filepath); files = [(_extract_label(n, labels), _resolve_hyper_path(params.filepath, n)) for n in names]
else: files = [(None, _resolve_hyper_path(params.filepath))]
with _get_hyper_process() as hyper: for heading, path in files:
    if heading: lines.append(f"## Extract: {heading}\n")
    try: with Connection(hyper.endpoint, path) as conn: file_lines, count = _table_lines(conn)
    except HyperException as e: if heading: raise ValueError(f"Could not open extract {heading}: {e}") from e; else raise
    lines += file_lines; if heading and count == 0: lines.append("_no tables_\n"); total += count
total == 0 -> "No tables found in this Hyper file."; otherwise today's "**Total:**" line and hint
```

Before writing the "names that entry" test, confirm with a scratch probe
(`.scratch/test_probe_114.py`) that opening non-Hyper bytes with `Connection` raises
`HyperException`. If it raises another exception type, catch that type too, so the error still
names the entry. Delete the probe afterwards.

## DATA

Reply with two extracts (the last line is the hint, as today):

```
# Tables in 'two.twbx'

## Extract: 'Data/Extracts/a.hyper' (Orders)

## Schema: `Extract`

- **Orders** — 1 columns, 3 rows
## Extract: 'Data/Extracts/b.hyper'

_no tables_

**Total:** 1 table(s)
```

The exact blank lines follow from today's `"...\n"` items joined by `"\n"`. Tests assert on the
lines, not on the blank lines.

## TESTS

`tests/conftest.py`: add a factory fixture, shared with step 3.

- `make_hyper(name, table, column, values) -> Path` writes `tmp_path/hypers/<name>` with the
  table `"Extract".<table>` and one INTEGER column holding `values`. With `table=None`, the file
  has no table. The column is created with `CREATE SCHEMA "Extract"` and `CREATE TABLE`.

`tests/tools/test_hyper.py`, built with `make_hyper` and `make_twbx` (step 1):

- One extract, reply unchanged: run the list on `rich_twbx_path` and on `credit_limit_hyper`
  and compare each reply with a literal. Capture both literals on the unchanged code, before
  editing the tool. Neither reply contains "## Extract:".
- Two extracts holding different tables (`Orders`/"Amount" and `People`/"Age"): one heading per
  file with its datasource captions from the `.twb`, both table lines, and "**Total:** 2 table(s)".
- Two extracts, one of them without tables: "_no tables_" under its heading, and the total
  counts the other file. Both without tables: "No tables found in this Hyper file."
- One entry holds bytes that are not a Hyper file: the reply starts with "Error" and names that
  entry.
- An unreadable `.twb` (`"<workbook"`) and a missing one (`twb=None`): the headings are there,
  without datasource captions.

Slow or integration tests: none (the project defines no markers).
