# Step 8 — `filters_worksheet.py`: matcher, replace rule, relative date filters, position

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_8.md`). Implement step 8 only:
> write the tests in `tests/tools/test_filters_worksheet.py` (new) and `tests/test_schemas.py` first, see them fail, then
> change `src/tableau_local_mcp/tools/filters_worksheet.py`. All checks must pass; finish with one commit.

## WHERE

- `src/tableau_local_mcp/tools/filters_worksheet.py`
- `tests/tools/test_filters_worksheet.py` (new; uses the `write_twb` and `run_tool` fixtures),
  `tests/test_schemas.py` (uses `run_tool`)

## WHAT

Tools changed (input schemas unchanged; only descriptions): `tableau_add_worksheet_filter`,
`tableau_remove_worksheet_filter`, `tableau_add_relative_date_filter`. New module-level items:

```python
_RANGE_TYPES = {"last": "last", "lastn": "last", "next": "next", "nextn": "next",
                "current": "current", "todate": "todate"}
_PERIODS = {"years": "year", "quarters": "quarter", "months": "month", "weeks": "week", "days": "day"}

def _remove_same_field_filters(view: etree._Element, column_ref: str) -> None:
    """Remove filters on the same datasource and prefix:name as column_ref, any suffix."""
```

## HOW

Imports: add `_insert_after_last`, `_ref_matches_field`, `_VIEW_PRECEDING` from `xml_helpers`.

`tableau_add_worksheet_filter`:
- Build the filter detached: `filt = etree.Element("filter", nsmap=nsmap)` instead of `SubElement(view, …)`.
- Delete the existing exact-ref removal loop. After the filter is fully built (all mode checks passed):
  `_remove_same_field_filters(view, qualified_ref)` then `_insert_after_last(view, filt, _VIEW_PRECEDING)`.

`tableau_remove_worksheet_filter`:
- `ds, _ = _find_ws_datasource(root, ws)`; match with `_ref_matches_field(ds, filt.get("column", ""), params.field_name)`.

`tableau_add_relative_date_filter`:
- `_find_ws_datasource(root, ws, params.datasource_name)`.
- Validate in the tool, before changing anything:
  - `rt = _RANGE_TYPES.get(params.range_type.lower())`; `None` → error listing the allowed values;
  - `period = _PERIODS.get(params.period_type.lower())`; `None` → error (as today);
  - `rt in ("last", "next")` and (`range_n is None` or `< 1`) → error;
  - `rt in ("current", "todate")` and `range_n is not None` → error;
  - column `datatype` not in `("date", "datetime")` → `Error: Field 'X' is not a date or datetime field.`
- Offsets and reply (`p` = `params.period_type.lower()`, e.g. "months"):
  `last` → `-(n-1)`, `0`, "last n p"; `next` → `1`, `n`, "next n p";
  `current` → `0`, `0`, "current {period}"; `todate` → `0`, `0`, "{period} to date".
  `include-future` = `"false"` for `todate`, else `"true"`.
- Build detached `<filter class="relative-date" column="[ds].[none:Name:qk]" first-period last-period
  include-future include-null period-type-v2/>`; then `_remove_same_field_filters` and `_insert_after_last`.
- Descriptions: `range_type` → "'last'/'lastn' or 'next'/'nextn' (need range_n), 'current', 'todate'";
  `range_n` → "Number of periods (1 or more) for last/lastn/next/nextn; not allowed for current/todate";
  `datasource_name` → "Datasource name (detected from the worksheet if omitted)".

## ALGORITHM

`_remove_same_field_filters`:
```
key = column_ref.rsplit(":", 1)[0] if column_ref.count(":") >= 2 else column_ref
for f in view.findall("filter"):
    col = f.get("column", "")
    if (col.rsplit(":", 1)[0] if col.count(":") >= 2 else col) == key:
        view.remove(f)
```

## DATA

Relative date XML for last 3 months:
`<filter class="relative-date" column="[federated.a].[none:Order Date:qk]" first-period="-2" last-period="0" include-future="true" include-null="false" period-type-v2="month"/>`.
Reply: `✅ Added relative date filter on **Order Date**: **last 3 months**` (other lines unchanged).

## TESTS

`tests/tools/test_filters_worksheet.py`:
- Remove worksheet filter `Sales` with filters on `sum:Sales:qk` and `sum:Sales Target:qk` → only the first
  removed; `Region` doesn't remove a filter just because the datasource name contains it; caption of a
  calculated field removes its filter; `Order Date` removes `yr:` and `mn:` filters; `yr:Order Date:ok`
  removes only that one.
- Relative date, parametrised over the six range types (last, lastn, next, nextn, current, todate) →
  exact `first-period`, `last-period`, `include-future`, `period-type-v2`; no `period-type`,
  `range-type`, `range-n`; reply text ("last 3 months", "next 3 months", "current month",
  "month to date").
- Errors: `range_type="foo"`; last/next with `range_n` missing or `0`; current/todate with `range_n=2`;
  a string field → each returns `Error …` and the worksheet is unchanged.
- `datasource_name` is honoured: two datasources both with `Order Date`, worksheet uses the first,
  `datasource_name` names the second → column ref uses the second.
- Adding twice for the same field (once with an existing `none:Order Date:nk` filter) → one `none:`
  filter; an existing `yr:Order Date:ok` filter stays.
- `tableau_add_worksheet_filter` replaces an existing `none:Region:ok` filter when adding
  `none:Region:nk`.
- Position: in a view `datasources, datasource-dependencies, aggregation`, a new filter goes before
  `aggregation`.

`tests/test_schemas.py`:
- Add `<column caption='Order Date' datatype='date' name='[Order Date]' role='dimension' type='ordinal' />`
  to `TWB`.
- On `workbook_with_sheet`: `tableau_add_worksheet_filter` (Region include) and
  `tableau_add_relative_date_filter` for each range type → `schema_errors(path) == []`.

Slow / integration tests: none.
