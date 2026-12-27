# Step 1: CSV rules for the extract — blank lines, `inf`, typed cells

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_1.md` only.
> Write the tests first, then the code. Run the project's checks and the tests, then commit
> tests and code in one commit.

## WHERE

- `src/tableau_local_mcp/csv_workbook.py`
- `tests/test_csv_workbook.py`

## WHAT

1. `_read_csv(given, data)`: unchanged signature. The data rows skip blank lines
   (`csv.reader` gives `[]` for them). The header check stays as it is, so a blank first
   row is still refused.
2. `_column_types(header, rows)`: unchanged signature. A column is `real` only if every
   non-empty value matches `_REAL` **and** `math.isfinite(float(v))`. A column with a value
   that becomes `inf` stays `string`.
3. New:

   ```python
   def _typed_rows(
       types: list[str], rows: list[list[str]]
   ) -> list[tuple[str | float | date | None, ...]]:
       """Return each row with one value per column, as the extract stores it."""
   ```

## HOW

- `import math` in `csv_workbook.py`. No other new imports.
- `_typed_rows` is used in step 3 by the tool. Until then only its tests call it.

## ALGORITHM

```text
_read_csv:     return separator, header, [r for r in rows[1:] if r]
_column_types: real only if all(_REAL.fullmatch(v) and math.isfinite(float(v)) for v in filled)
_typed_rows, for each row, for each column i with type t:
    cell = row[i] if i < len(row) else ""          # missing cell; extra cells dropped
    if cell == "" or (t != "string" and not cell.strip()): None
    elif t == "date": date.fromisoformat(cell)
    elif t == "real": float(cell)
    else: cell                                     # text kept as is, spaces included
```

## DATA

`_typed_rows` returns one tuple per data row, each of length `len(types)`, holding
`datetime.date`, `float`, `str` or `None`.

## TESTS

Write in `tests/test_csv_workbook.py` (no Hyper needed):

- Blank lines between and after data rows are skipped: `"a,b\n1,2\n\n3,4\n\n"` gives two rows.
  `test_missing_header_is_refused` (blank first row) still passes unchanged.
- A value such as `"9" * 400` makes the column `string`; the column is not named as
  unrecognised (all values are integers).
- `_typed_rows`:
  - date, real and text columns give `date`, `float` and `str`;
  - empty and missing cells give `None` in every column;
  - a cell of only spaces gives `None` in date and real columns and stays `"  "` in a
    text column;
  - extra cells are dropped, every tuple has `len(types)` values;
  - no rows give `[]`.

Slow or integration tests: none.
