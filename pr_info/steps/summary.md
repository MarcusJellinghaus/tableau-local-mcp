# Summary: show a field's values for dashboard design (#188)

## Goal

`tableau_describe_hyper_table` gets three options, `field`, `page` and `search`. With `field`,
the reply shows that field's values instead of the column list and sample rows:

- text and yes/no fields: at most 20 values per page, most rows first, the number of different
  values, `page` for the next 20, `search` (text fields only) for values containing a text;
- date and number fields: the smallest and the largest value and the number of different values.

For dashboard design, not data analysis: no sums, averages, grouping, free queries or conditions
other than the text search. No new tool; the tool count stays.

## Architecture / design changes

- **New core module `src/tableau_local_mcp/extract_values.py`**, flat beside the other core
  modules. It holds both halves of the feature, so `tools/hyper.py` (close to the 600-line limit)
  only wires the options:
  1. *Field to extract column* (`_extract_column`): reads the workbook as it is in memory
     (`_parse_workbook`), so an unsaved calculated field is refused like a saved one. Only the
     `metadata-record` entries under `<extract><connection class='hyper'>` of the datasources whose
     `dbname` is the chosen extract entry count; the federated connection's second set is ignored.
     `local-name` gives the field, `remote-name` the extract column, `parent-name` the `<relation>`
     whose `table` attribute (`[Extract].[Extract]`) gives the table. The field is matched through
     the existing `_known_fields` (caption, internal name) or by its extract column.
  2. *Values of a column* (`_values_reply`): reads the column type from the open Hyper connection,
     picks one of two kinds (list: text and yes/no; range: number, date, time, timestamp), runs at
     most two short queries and writes the reply.
- **Layers**: `extract_values` joins the existing layer line `hyper_engine | worksheet_view` in
  `.importlinter`. It imports `formula_fields` and `formula_text` (both lower) and
  `tableauhyperapi`; it doesn't import `hyper_engine`, because the tool passes the open connection,
  nor `workbook_io`, because the tool parses the workbook and passes its root.
- **Tool (`tools/hyper.py`)**: `HyperTableInput` gets `field`, `page`, `search` and one
  `model_validator` (decision 11). The describe tool branches once: with `field`, it finds the
  column (workbook lookup for a `.twbx`, the table's own columns for a plain `.hyper`) and returns
  `_values_reply`. Without `field` the reply is unchanged. The existing table choice is moved into
  a helper `_pick_table` so both paths use it.
- **Safety**: read-only, inside the project folder (existing `_resolve_hyper_path`, `_check_path`).
  Names are quoted with `Name`/`TableName`; the search text goes in through
  `escape_string_literal`, and the search uses `POSITION(LOWER(..) IN LOWER(..))`, not `LIKE`, so
  `%` and `_` are plain characters.

## Decisions taken in the plan

| Topic | Decision |
|---|---|
| Modules | One new core module (finding the column plus querying), as the issue asks |
| Several extracts | Unchanged: a `.twbx` with several extracts still needs `extract_name`. Inside the extract, `field` finds its table; `table_name` only narrows it down (decision 15) |
| Datasources searched | Only the datasources whose hyper connection is the chosen extract, plus `Parameters` (for its refusal). Fields of other datasources count as unknown |
| Refusals | One shared message for calculated field, bin, group and set (decision 7 gives them the same message), one for a parameter, one for an unknown field, one for the same name on two columns (listing bare columns, which `field` accepts), one for a column whose table the extract doesn't name |
| Stable spelling | Group by the column, show `MIN(column COLLATE "binary")` for text; sort ties by that value. Same expression for every text column, no collation branch |
| Line breaks in a value | Written as `\n` and `\r`, so one value stays on one line (decision 13); `|` is not escaped |
| "Filters not applied", aliases | In the description only; replies stay short. Reply notes only for NULLs (decision 8) and cut values (decision 10) |

## Reply formats (decision 12, plus the range form)

```
Region: values 1-20 of 143, most rows first; next: page 2
Region: matches 21-37 of 37 for "east", most rows first
Region: no value contains "xyz"
Region: page 9 is past the end; 37 matches for "east", 2 pages
Region: page 9 is past the end; 143 values, 8 pages
Region: no values
Order Date: 2025-01-14 to 2025-12-30, 49 different values
```

Values follow, one per line. Closing notes when they apply:
`some rows have no value (NULL)` and `values longer than 100 characters are cut, marked with …`.

## Files

Created:

- `src/tableau_local_mcp/extract_values.py`
- `tests/test_extract_values.py` (field to column, XML only)
- `tests/test_extract_values_queries.py` (values on Hyper files built in the test)
- `tests/tools/test_hyper_values.py` (the tool end to end)

Modified:

- `src/tableau_local_mcp/tools/hyper.py` (input options, validator, `_pick_table`, branch, description)
- `.importlinter` (layer line)
- `docs/architecture/architecture.md` (module entry, import rule)
- `tests/tool_snapshot.json`, `tests/description_snapshot.json` (regenerated)
- `tests/test_mcp_client.py` (`TOOL_LIST_LIMIT` only if the measurement needs it)
- `README.md` (the `tableau_describe_hyper_table` line)
- `tests/LLM_TEST_PLAN.md` (new HYP case, HYP-02 Check column, coverage row)

## Steps

1. `step_1.md`: field to extract column (`_extract_column`), layer and architecture entry.
2. `step_2.md`: values of a column (`_values_reply`).
3. `step_3.md`: the tool options, description and snapshots.
4. `step_4.md`: `README.md` and `tests/LLM_TEST_PLAN.md`.
