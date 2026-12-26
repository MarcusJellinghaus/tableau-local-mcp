# Step 11: `tableau_list_filters`: one line per filter, all values per sheet

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_11.md`). Implement
> step 11 only:
> 1. Write the tests.
> 2. Rewrite `tableau_list_filters`:
>    - read the direct worksheets and datasources only;
>    - without a name: one line per filter with its number of values;
>    - with `worksheet_name`: that sheet's filters with every included and excluded value;
>    - datasource filters: all of them without a name; with `worksheet_name`, only those
>      of the datasources the sheet uses.
> 3. Update the old Markdown tests, the docstring and `README.md`, and add a row to
>    `tests/tools/test_reply_sizes.py`.
>
> Finish with all checks passing and one commit.

## WHERE

- Modified: `src/tableau_local_mcp/tools/filters.py`
- New: `tests/tools/test_filters_compact.py`
- Modified: `tests/tools/test_filters.py` and other tests asserting `# Filters in`,
  `## Worksheet:` or `Include (`; `tests/tools/test_reply_sizes.py`; `README.md`

## WHAT

```python
@dataclass(frozen=True)
class _FilterValues:
    kind: str                 # the filter's class
    included: list[str]
    excluded: list[str]
    other: list[str]          # "range 0 to 100", "relative date …", "all members of …", "include nulls true"

def _read_filter(filt: etree._Element) -> _FilterValues: ...   # today's _parse_filter_element, as data, nothing cut
def _filter_line(field: str, values: _FilterValues) -> str: ...      # overview
def _filter_details(field: str, values: _FilterValues) -> str: ...   # all values
```

## HOW

- Field names come from `worksheet_view`:
  - `_readable_ref` in the overview (`Region`, `SUM(Amount)`);
  - `_short_ref` with the sheet's own datasource in the details.
- Datasource filters are read from `./datasources/datasource` (not Parameters), sheets
  from `./worksheets/worksheet`.
- With `worksheet_name`, only the filters of the datasources that sheet uses are shown:
  those named by its `datasource-dependencies`, matched by internal name.
- `_fit`, `_wrap` and `_matches` come from `reply_stop`.
- The worksheet lookup by name stays case-insensitive, as today, and a missing sheet
  still raises with "Available: …".

## ALGORITHM

```
ds_items = [(ds caption, filter) for top datasources]; sheets = direct worksheets, narrowed by worksheet_name
if worksheet_name:
    used = {d.get("datasource") for d in sheet.findall(".//datasource-dependencies")}
    blocks = details of the filters of the datasources in used + that sheet's filter details
    the sheet has no filters -> line "<sheet> has no filters." (after any datasource filters)
    return _fit(blocks, hint="worksheet_name")
lines = [f"{owner}: {_filter_line(...)}" for every filter]; none -> "No filters found in this workbook."
return _fit(lines, head=f"{n} filters", hint="worksheet_name")
```

## DATA

- Overview: `Sheet 1: Region (categorical, 12 values)`, `Sheet 1: Region (categorical,
  excludes 11 values)`, `Sheet 1: SUM(Amount) (quantitative, range 0 to 100)`,
  `datasource Sales: Region (categorical, 2 values)`.
- Details: `none:Region:nk (categorical)`, then `_wrap("include", …)` and
  `_wrap("exclude", …)` with every value, and the `other` parts one per line.

## TESTS

`tests/tools/test_filters_compact.py`:
- the overview names every filter with its count;
- `worksheet_name` shows more than 10 included and more than 10 excluded values in full;
- a sheet without filters: the reply says so about the sheet, not the workbook;
- a story's nested worksheet copies are not listed;
- `worksheet_name` contains nothing about the other sheets' filters;
- two datasources, each with a datasource filter, and a sheet that uses only one
  (`tests/two_datasources.py`): `worksheet_name` shows that datasource's filter and not
  the other's; the overview without a name shows both;
- above the stopping point: ends after a complete line, `filter by worksheet_name`.

Add the `tableau_list_filters` row to `tests/tools/test_reply_sizes.py`; extend
`tests/compact_workbook.py` with a few filters if it has none yet.

Slow or integration tests: none.
