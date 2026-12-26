# Step 9: Filters and sorts

## LLM prompt

Read `pr_info/steps/summary.md` (especially "Topic step recipe") and this file. Implement step 9
only: the new replies of the worksheet filter, datasource filter and sort tools. One commit.

## WHERE

- `src/tableau_local_mcp/tools/filters_worksheet.py`: `tableau_add_worksheet_filter`,
  `tableau_remove_worksheet_filter`, `tableau_add_relative_date_filter`
- `src/tableau_local_mcp/tools/filters_datasource.py`: `tableau_add_datasource_filter`,
  `tableau_remove_datasource_filter`
- `src/tableau_local_mcp/tools/sorts.py`: `tableau_add_sort`, `tableau_remove_sort`
- `tests/schema_cases/reply_cases_filters.py` (new), registered in `test_reply_snapshot.py`
- Tests asserting these replies: `tests/tools/test_filters_worksheet.py` (586 lines: only shrink
  it), `test_filters_datasource.py`, `test_filter_box.py`, `test_sorts.py` and others found by a
  search for the tool names

## WHAT: target texts

| Tool | Reply | Notes that stay |
|---|---|---|
| `add_worksheet_filter` | `Added filter none:Region:nk on 'Sheet 1'.` / `Replaced filter none:Region:nk on 'Sheet 1'.` | resolved field in short form, "Replaced" (today it replaces silently) |
| `remove_worksheet_filter` | `Removed 2 filters from 'Sheet 1'.` | count |
| `add_relative_date_filter` | `Added relative date filter of 'Order Date' on 'Sheet 1'.` / `Replaced …` | datasource note. No resolved field: it always uses `none:…:qk` |
| `add_datasource_filter` | `Added datasource filter on 'Region'; applies to all worksheets of 'Sales'.` / `Replaced …` | the "all worksheets" note |
| `remove_datasource_filter` | `Removed 1 datasource filter from 'Sales'.` | count |
| `add_sort` | `Added sort of 'Region' on 'Sheet 1'.` / `Replaced sort …` | datasource note |
| `remove_sort` | `Removed 1 sort from 'Sheet 1'.` | count |

## HOW

- "Replaced": probe how each add tool removes an existing filter or sort of the same field today
  (`worksheet_xml` "replacing same-field filters"). Use what it removed for the verb:
  `worksheet_xml._remove_same_field_filters` already returns the removed refs as `list[str]`;
  don't search twice.
- Short form of the field as in step 7 (`_split_chain`, `_unbracket`).
- The datasource note: `_datasource_note(root, params.datasource_name, ds)` for
  `add_relative_date_filter` and `add_sort`. Probe that both pick a datasource themselves when
  `datasource_name` is left out and the workbook has several.
- Counts through `_count`.

## ALGORITHM

```
add_worksheet_filter:
  removed = _remove_same_field_filters(view, column_ref)   # list[str] of removed refs
  verb = "Replaced" if removed else "Added"
  return _reply(f"{verb} filter {short} on '{sheet}'.")
```

## DATA

`str`.

## TESTS

- `tests/schema_cases/reply_cases_filters.py`, with `ReplyCase`s for:
  - "Added" and "Replaced" for each of the four add tools, with a `setup` that adds the first
    one;
  - the short field of `add_worksheet_filter`, with a `then` `tableau_remove_worksheet_filter`
    using it;
  - the "all worksheets" note;
  - the datasource note of `add_sort` and `add_relative_date_filter` with two datasources;
  - the counts of the three remove tools.
- Rewrite or delete old assertions as in the recipe.
- Regenerate `tests/reply_snapshot.json`: only these tools' replies change.
- Slow or integration tests: none
