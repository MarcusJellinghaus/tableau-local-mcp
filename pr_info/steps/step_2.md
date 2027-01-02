# Step 2: `list_filters` and `describe` show start values

## LLM prompt

> Read `pr_info/steps/summary.md` and `pr_info/steps/step_2.md`, and issue #275. Step 1 is
> done. Implement step 2 only, tests first. Finish with the project's checks passing.

## WHERE

- `src/tableau_local_mcp/bin_values.py`
- `src/tableau_local_mcp/describe/sheets.py`, `describe/markdown_sheets.py`
- `src/tableau_local_mcp/tools/filters.py`
- `docs/architecture/architecture.md` (the `bin_values.py` entry: reading)

## WHAT

`bin_values.py`:

```python
def _bin_reader(
    root: etree._Element,
    own: etree._Element | None,   # the sheet's datasource
    ws: etree._Element,
    column: str,                  # the filter's column
) -> Callable[[str], str] | None: ...

# whole numbers by number, then other stored values as text, "%null%" last
def _bin_order(stored: str) -> tuple[int, int, str]: ...
```

`describe/sheets.py`:

```python
@dataclass(frozen=True)
class _FilterValues:
    ...                          # existing four fields
    included_extra: int = 0      # bins of ranges beyond one per entry
    excluded_extra: int = 0
    in_order: bool = False       # lists are already sorted by bin number

def _read_filter(
    filt: etree._Element, start: Callable[[str], str] | None = None
) -> _FilterValues: ...
```

## HOW

- Pass `_bin_reader(...)` only for worksheet filters: `filters.py` (overview and details,
  with `_sheet_datasource(root, ws)`) and `markdown_sheets._worksheet_section`.
  Datasource filters call `_read_filter(filt)` as today.
- `filters._filter_line`: count is `len(list) + extra`.
- `markdown_sheets._filter_lines`: with `in_order`, unquote but don't sort.
- `read_xml` is unchanged.

## ALGORITHM

`_bin_reader`:

```
ds, instance = _stored_parts(root, own if own is not None else root, column)
col = _plain_bin(ds, instance)
if col is None: definition missing only if instance is [none:<name>:<suffix>],
    ds has no column of that name and ws's datasource-dependencies copy of ds
    is a bin; else return None (so min:, cnt:, sum: are never "bin number n")
scale = None if col is missing or has size-parameter, else _scale(col)
convert(s): "%null%" or not -?\d{1,30} -> s
            scale is None -> "bin number {s}"; else _shown_number(peg + int(s) * size)
```

`_bin_order`: `-?\d{1,30}` -> `(0, int(stored), "")`; `"%null%"` -> `(2, 0, "")`; any
other text -> `(1, 0, stored)`, without calling `int()`.

`_read_filter` with `start`:

```
entries = the union's children, else the groupfilter itself (for except: of each child)
entry = (member, member) or (from, to); others are skipped
sort entries by _bin_order(low)
shown = start(low), or "{start(low)} to {start(high)}" for a range
extra += high - low for whole numbers
a top-level function "range" counts as included, not "function range"
```

Without `start` the code path stays as it is: ranges are not read.

## DATA

E.g. `include: 500, 1000 to 2500, %null%`; overview `6 values` for bins 1, 2–5, `%null%`.

## TESTS

New `tests/tools/test_bin_filters_reading.py` (uses `bin_samples.py`):

- write with `add_worksheet_filter`, then `list_filters` shows the same start values
  (overview counts and `worksheet_name` details), include and exclude
- a range inside `union`, inside `except` and at the top level; range 2–5 counts 4
- `describe` sorts by number (`500` before `1000`), `%null%` last
- parameter bin, unusable size and missing definition show `bin number n`; a stored value
  that is no whole number stays as stored
- `min:` of a bin and a datasource filter on a bin are shown as stored

The existing `tests/describe/test_describe_sheets.py` passes unchanged.

Slow or integration tests: none.
