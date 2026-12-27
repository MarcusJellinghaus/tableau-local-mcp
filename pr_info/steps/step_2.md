# Step 2: CSV reading and type detection

## LLM prompt

Read `pr_info/steps/summary.md`, issue #144 (decisions 3, 4, 8, 9, 10, 12) and this file.
Implement step 2 only, test first: create the core module `src/tableau_local_mcp/csv_workbook.py`
with the CSV helpers below. No tool module yet: a module under `tools/` needs a registered tool
and a `CLIENT_CASES` row (`tests/test_tool_failures.py`), which step 4 adds. Run the project's
checks, then make one commit.

## WHERE

- `src/tableau_local_mcp/csv_workbook.py` (new core module; module docstring: "Read a CSV file
  and build a new workbook package from it.")
- `.importlinter`: add `csv_workbook` to the layer
  `workbook_io | dashboard_xml | … | field_columns | formula_fields` (the contract is
  exhaustive; the module imports `twb_writer` and `formula_text`, both lower layers)
- `tests/test_csv_workbook.py` (new)

## WHAT

```python
_SEPARATORS = (",", ";", "\t", "|")
_REAL = re.compile(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?")  # fullmatch; 1846.50, 12, -3, 0.5
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")    # fullmatch, then date.fromisoformat
_NUMBER_OR_DATE_LIKE = re.compile(r"[0-9\s.,:/'+\-]*[0-9][0-9\s.,:/'+\-]*")  # fullmatch

def _read_csv(given: str, data: bytes) -> tuple[str, list[str], list[list[str]]]
def _separator(text: str) -> str
def _column_types(header: list[str], rows: list[list[str]]) -> tuple[list[str], list[str]]
def _package_name(csv_path: str) -> str
```

- Digits are ASCII only (`[0-9]`, not `\d`), so values with other digits such as `١٢` stay
  text.
- `_read_csv`: decodes and parses the CSV file's bytes `data` (the caller reads the file once);
  returns `(separator, header, data rows)`. Refusals raise `ToolFailure` naming `given` (the
  path as the caller wrote it):
  - not UTF-8 (`UnicodeDecodeError` from decoding with `utf-8-sig`): say it is not UTF-8 and
    that it must be saved as UTF-8; a UTF-16 file fails here too;
  - `csv.Error` (this includes the field size limit): `Could not read '<given>' as CSV: <reason>`;
  - no header row (empty file): say the first row must hold the column names;
  - an empty header name (blank after strip): name its column number (1-based);
  - duplicate header names, ignoring letter case (the field lookups of the server ignore case
    as a fallback): name the duplicate.
- `_separator`: of `_SEPARATORS`, the one whose first record (parsed with `csv.reader`, so quotes
  count) has the most fields; on a tie or a single column, the comma.
- `_column_types`: one datatype per header column, `"date"`, `"real"` or `"string"`, and the
  names of the columns that stayed text because their number or date format isn't recognised.
  A missing cell of a short row counts as empty; extra cells are ignored.
- `_package_name`: the CSV file's stem with every character except letters, digits (`str.isalnum`),
  space, `_` and `-` replaced by `_`, then `.csv`.

## ALGORITHM

```
_column_types, per column i:
    values = [row[i] if i < len(row) else "" for row in rows]
    filled = [v for v in values if v.strip()]
    if filled and all(_DATE.fullmatch(v) and _is_date(v) for v in filled): "date"
    elif filled and all(_REAL.fullmatch(v) for v in filled): "real"
    else: "string"; named as unrecognised if filled and all(_NUMBER_OR_DATE_LIKE.fullmatch(v))
```

`_is_date(v)`: `date.fromisoformat(v)` without `ValueError` (refuses `2025-02-30`).

## DATA

- `_read_csv` → `(",", ["Order Date", "Amount"], [["2025-01-14", "1846.50"], …])`
- `_column_types` → `(["date", "real"], [])`; with `Price` holding `1.846,50`:
  `(["date", "string"], ["Price"])`
- `_package_name("data/Sales 2025 (v2).csv")` → `"Sales 2025 _v2_.csv"`

## TESTS

`tests/test_csv_workbook.py` (`_read_csv` gets the CSV content as bytes, no files):

- separators: comma, semicolon, tab, pipe; a quoted header `"a,b";c` splits by `;`; a tie and a
  single column give the comma
- UTF-8 with and without BOM read the same header; Latin-1 bytes and UTF-16 are refused
- empty file, an empty header name, duplicate names (`Amount`, `amount`) refused
- a field longer than `csv.field_size_limit()` is refused as a `ToolFailure`
- special names kept as given: `Größe €`, `Size [cm]`, `a,b` (quoted), `R&D 'x' "y"` (quoted)
- types: `1846.50`, `12`, `-3` → real; `2025-01-14` → date; text for `01234` (postcode),
  `1e5`, `nan`, `1_000`, `20250114`, `1.846,50`, `14.01.2025`, `2025-01-14 10:00`, `true`,
  `2025-02-30`, non-ASCII digits `١٢` and `٢٠٢٥-٠١-١٤` (neither real nor date); empty cells
  ignored; an all-empty column → string, not named
- unrecognised names: `1.846,50` and `14.01.2025` columns named, a text column of words not named
- `_package_name` with spaces, brackets, `€`, umlauts

Slow or integration tests: none.
