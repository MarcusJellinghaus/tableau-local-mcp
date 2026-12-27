# Step 2: the values of a column

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_2.md`) only.
> Write the tests first, then the code. Add `_values_reply` and its helpers to
> `src/tableau_local_mcp/extract_values.py` as described below, probe the Hyper behaviour listed
> under HOW before relying on it, and make all project checks pass. One commit.

## WHERE

- Change: `src/tableau_local_mcp/extract_values.py`
- New: `tests/test_extract_values_queries.py`
- Change: `docs/architecture/architecture.md`: extend the `extract_values.py` bullet with the
  values queries (two kinds, at most two queries, search through `POSITION`/`LOWER`)

## WHAT

```python
PAGE_SIZE = 20       # values per page
VALUE_CHARS = 100    # longest value before it is cut

def _values_reply(
    conn: Connection, label: str, table: TableName, column: str,
    page: int, search: str | None,
) -> str:
    """The reply for one field: the heading line, one value per line, closing notes."""

def _kind(sql_type: SqlType) -> str:          # "list", "range"; refuses other types by name
def _value_text(value: object) -> tuple[str, bool]:   # one value as a line, and whether it was cut
```

Private helpers for the list and range queries may be split out as the code needs; keep them few.

## HOW

- Imports: `Connection`, `Name`, `SqlType`, `TableName`, `TypeTag`, `escape_string_literal`
  from `tableauhyperapi`.
- Column type: `conn.catalog.get_table_definition(table).get_column_by_name(column).type`.
- Kinds: list = `TEXT`, `VARCHAR`, `CHAR`, `BOOL`; range = `SMALL_INT`, `INT`, `BIG_INT`,
  `NUMERIC`, `FLOAT`, `DOUBLE`, `DATE`, `TIME`, `TIMESTAMP`, `TIMESTAMP_TZ`. Anything else →
  `ToolFailure` naming the type (decision 17).
- Refusals by kind (decisions 4, 5): range with `page > 1` or a search; `BOOL` with a search.
- Probe first, in `.scratch/test_probe_188.py`, and delete it afterwards:
  `LOWER` on `Ä` and `Ж`; a column created as `TEXT COLLATE "en_US_ci"` (or the collation name
  Hyper accepts) and `MIN(col COLLATE "binary")` on it; `MAX` of a `DOUBLE` column holding NaN;
  `str()` of Hyper `Date`, `Time` and `Timestamp` values. If no spelling of a binary collation
  works on a case-insensitive column, write one line to `pr_info/.blocked.txt` and stop.

## ALGORITHM

```
c, cond = Name(column), POSITION(LOWER(lit) IN LOWER(c)) > 0  if search else TRUE
range kind: one query  MIN(c), MAX(c), COUNT(DISTINCT c), COUNT(*) - COUNT(c)
            → "<label>: <min> to <max>, N different values" or "<label>: no values"
list kind:  total, nulls = COUNT(DISTINCT CASE WHEN cond THEN c END), COUNT(*) - COUNT(c)
            rows = SELECT <v> FROM t WHERE c IS NOT NULL AND cond GROUP BY c
                   ORDER BY [MAX(CASE WHEN LOWER(c) = LOWER(lit) THEN 1 ELSE 0 END) DESC,] COUNT(*) DESC, v
                   LIMIT 20 OFFSET (page - 1) * 20      # v = MIN(c COLLATE "binary") for text, c for BOOL
            total 0 → no values / no match;  no rows → page past the end;  else heading + values
```

## DATA

Heading lines (decision 12):

- `Region: values 1-20 of 143, most rows first; next: page 2` (no `; next: …` on the last page)
- `Region: matches 21-37 of 37 for "east", most rows first`
- `Region: no value contains "xyz"`; `Region: no values`
- `Region: page 9 is past the end; 37 matches for "east", 2 pages`
  (`143 values, 8 pages` without a search)
- `Order Date: 2025-01-14 to 2025-12-30, 49 different values`

Values, one per line (`_value_text`): `""` for empty text, `true`/`false`, numbers as `str()`
(no separators, no rounding), dates and times as `str()`, text cut at `VALUE_CHARS` with `…`,
`\r` and `\n` written as `\\r` and `\\n`, `|` unchanged.

Closing notes: `some rows have no value (NULL)` when the column has NULLs, without a search only;
`values longer than 100 characters are cut, marked with …` only when a shown value was cut, with
or without a search.

## TESTS

`tests/test_extract_values_queries.py`: a local helper builds a `.hyper` in `tmp_path` from a
`CREATE TABLE "Extract"."Extract" (...)` text and `INSERT` rows (through
`hyper_engine._get_hyper_process()`), opens a `Connection` and calls `_values_reply`.

- more than 20 values: 20 shown with the total and `next: page 2`; page 2 shows the rest
- equal frequencies across two pages: pages 1 and 2 together hold every value once
- fewer values; a date, a time, a timestamp and a number column; NaN is the largest; an empty
  table and an all-NULL column → `no values`
- NULL and empty text: NULL not counted, note added; `""` is a value
- search: a match, no match, other letter case, `%` and `_` as plain characters, an umlaut and a
  Cyrillic letter in the other case, search with page 2, a rare exact match comes first
- a page past the end, with and without a search
- yes/no column: `true`/`false`, `page` allowed, search refused
- range column: `page=2` and a search refused
- `CHAR` and `VARCHAR` handled like text; `BYTES`, `INTERVAL` and `JSON` refused by type name
- a case-insensitive collation: `East`/`east` give one line, with the same spelling in every call
- a value over 100 characters is cut, with the note; a reply without long values has no cut
  note; a line break is written as `\n`; `|` stays

Slow or integration tests: none (the tests start a local Hyper process like the other Hyper tests).
