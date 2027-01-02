# Step 1: `add_worksheet_filter` takes a bin's start values

## LLM prompt

> Read `pr_info/steps/summary.md` and `pr_info/steps/step_1.md`, and issue #275. Implement
> step 1 only, tests first. Finish with the project's checks passing.

## WHERE

- New: `src/tableau_local_mcp/bin_values.py`
- `src/tableau_local_mcp/filter_xml.py`, `tools/filters_worksheet.py`
- `.importlinter`, `docs/architecture/architecture.md`
- `tests/test_mcp_client.py`, `tests/description_snapshot.json`
- `tests/LLM_TEST_PLAN.md`, `tests/llm_test_setups.py`

## WHAT

`bin_values.py`:

```python
class _Scale(NamedTuple):
    size: Fraction
    peg: Fraction

def _number(text: str) -> Fraction | None: ...          # checked text -> exact value
def _scale(col: etree._Element) -> _Scale | None: ...   # None: no usable size or peg
def _shown_number(value: Fraction) -> str: ...          # plain decimal: "500", "0.25"
def _plain_bin(ds: etree._Element, instance: str) -> etree._Element | None: ...
def _bin_filter_values(
    root: etree._Element,
    ds: etree._Element,
    instance: str,                  # info["qualified_name"], e.g. "[none:Size:ok]"
    filter_type: str,
    values: list[str] | None,
) -> list[str] | None: ...
```

## HOW

- `filters_worksheet.py`: one call after the `_row_info` block, its result passed to
  `_categorical_filter` instead of `params.values`:
  ```python
  values = _bin_filter_values(
      root, ds_elem, str(info["qualified_name"]), filter_type, params.values
  )
  ```
  Joining a shared filter and mode `all` have no values, so they stay untouched; the stored
  numbers of a joined filter are never translated.
- `filter_xml._member`: after the set branch, a column with
  `calculation[@class='bin']` returns `value` unchanged (no quotes).
- `values` description: add `for a bin: its start values, e.g. '500'`.
- Raise `TOOL_LIST_LIMIT` to the measured size (the failing assertion shows it).
  Regenerate `description_snapshot.json` by running `tests/test_tool_snapshot.py` with
  `env_vars={"UPDATE_TOOL_SNAPSHOT": "1"}`, then rerun without it.
- `.importlinter`: add `bin_values` to the line `workbook_io | … | csv_workbook`.
- `architecture.md`: an entry for `bin_values.py`.
- Parameter and source field names come from `xml_helpers._field_caption`:
  `_field_caption(root, calc.get("size-parameter"))` and
  `_field_caption(root, f"[{ds.get('name')}].{calc.get('formula')}")`.

## ALGORITHM

`_number`: full match of `-?(\d{1,30}(\.\d{0,30})?|\.\d{1,30})([eE][+-]?\d{1,2})?` with
`re.ASCII`, else None; `Fraction(text)`.

`_scale`: `size` and `peg` (missing `peg` = "0") through `_number`, then
`Fraction(repr(float(x)))` so float noise counts as `0.1`; None if either is no number or
size <= 0.

`_shown_number`: inside `localcontext(prec=60)`:
`format((Decimal(numerator) / denominator).normalize(), "f")`.

`_plain_bin`: instance matches `\[none:(.+):[a-z]{2}(:\d+)?\]`; return the direct `<column>`
of `ds` named `[\1]` that has `calculation[@class='bin']`.

`_bin_filter_values`:

```
col = _plain_bin(ds, instance); not a bin -> return values
filter_type quantitative -> refuse (range)
no values -> return values
size-parameter -> refuse          # before the size is read
_scale(col) is None -> refuse
per value: "%null%" kept; else n = (v - peg) / size, refuse no number / n not whole
return list(dict.fromkeys(str(n)))  # deduplicated before member/union is chosen
```

## DATA

Returns stored texts: plain integers (`"1"`, `"-2"`, `"0"`) and `"%null%"`.

Refusals (`ToolFailure`):

- no start: `'600' is no start of a bin of 'Size' (size 500). Nearest: 500, 1000.`
- no number: `'1,000' is not a number. A filter on the bin 'Size' (size 500) takes the start values of its bins, e.g. 0, 500.`
  (examples: `peg`, `peg + size`)
- parameter: `'Size' is sized by the parameter 'Step', so listed values would show other bins when it changes. Use mode 'all', or a range filter on 'Amount' with filter_type='quantitative' and apply_to='rows'.`
- unusable size: `'Size' has no usable bin size, so its bins have no start values. Set one with modify_field(bin_size=…).`
- range: `'Size' is a bin, which takes no range filter. Give the start values of its bins with filter_type='categorical', or filter the range of 'Amount' itself with apply_to='rows'.`
  (no example limits)

## TESTS

- New `tests/bin_samples.py`: a workbook with a bin on `Amount` (size, `peg`,
  `size-parameter`, datatype configurable), built with `set_samples.with_sales` and
  `BASE_TWB`, following `tests/tools/test_bin_size.py`.
- New `tests/test_bin_values.py`, parametrized:
  - accepted `500`, `500.0`, `5e2`, `-500`; refused `1,000`, `1_000`, `1/2`, `abc`, `nan`,
    `inf`, `1e5000000`, non-ASCII digits
  - size `0.1` and `0.10000000000000001` with start `0.3` -> `3`; size `0.25`
  - unusable size (missing, `0`, negative, `abc`, `inf`) and `peg` `abc`; `peg` other than 0
  - `_shown_number` gives no `-0`, `1E+3` or `2.0`
- New `tests/tools/test_bin_filters.py` (tool level, with schema validation):
  - include, exclude, shared filter; join without `values` copies the numbers, also for a
    parameter bin
  - `500` and `500.0` give one `member`; `%null%` and numbers unquoted, also for a bin of
    datatype string
  - each refusal leaves the file unchanged; range refused for modes `range`, `min`, `max`
    and with `apply_to='rows'`
  - mode `all` works for a parameter bin and an unusable size
  - `min:` of a bin is not translated
- `LLM_TEST_PLAN.md`: row `FILT-11` and add it to the "Worksheet filters" coverage row:
  `| FILT-11 | On Sheet 1 in demo.twbx, only show the orders whose bin in Amount (bin) starts at 500 or 1000. Save. | Setup: bin Amount (bin) of size 500. One filter on `[none:Amount (bin):ok]` with the members `1` and `2`, unquoted | full | |`
- `llm_test_setups.py`: `"FILT-11": _with_fields(_AMOUNT_BIN)` in `BEFORE`.

Slow or integration tests: none.
