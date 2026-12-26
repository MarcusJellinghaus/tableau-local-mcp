# Step 3: `tableau_list_fields` lists each field once, with role and type

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_3.md`) of issue #95.
Steps 1 and 2 are done: `_unbracket` and `_field_column` are in `xml_helpers.py`. Write the tests
first, then the code, and make all checks pass. This step is one commit.

## WHERE

- `src/tableau_local_mcp/tools/workbook.py`: `tableau_list_fields` and its imports.
- `docs/architecture/architecture.md`: only if a sentence there describes what `tableau_list_fields`
  lists (today none does; then leave it).

## WHAT

`tableau_list_fields(params: DatasourceSelector) -> str` keeps its signature, table header, columns
(`# | Name | Data Type | Role | Calculated | Format`), format logic and total line. Only the rows
change. Docstring: each field once, by internal name; raw connection fields with the role and type
Tableau gives them by default.

## HOW

- Import `_field_candidates`, `_field_column`, `_unbracket` from `xml_helpers` instead of
  `_own_columns` (keep `_own_columns` in the import only if still used in the module).
- Rows come in `_field_candidates` order: columns with a role (direct, then nested), then raw ones.
  So a field moves up once a property tool created its column.

## ALGORITHM

```python
fields: dict[str, etree._Element] = {}
for col in _field_candidates(ds):
    if col.get("datatype") == "table":
        continue                                  # the internal table object
    field = col if col.get("role") else _field_column(col)
    fields.setdefault(_unbracket(field.get("name", "")), field)
for i, (key, col) in enumerate(fields.items(), 1):
    name = col.get("caption") or key              # shown without brackets
    # dtype, role, calculated, format: as today, read from col
```

- "No columns found in datasource ..." when `fields` is empty; `**Total fields:** {len(fields)}`.

## DATA

- One row per internal name. Key = `_unbracket` of the bracketed name: as stored for columns with a
  role, as `_field_column` returns it for raw ones. So `[Size [cm]]]` and raw `Size [cm]` are one
  field; a raw column literally named `[x]` (`[[x]]]`) stays distinct from `x`.
- A calculated field `[Calculation_1]` captioned `Profit Ratio` and a raw column `Profit Ratio` are
  two rows.

## TESTS

Write or change:

- `tests/tools/test_workbook.py`: `test_list_fields_skips_copies_and_keeps_connection_columns`
  expects 8 rows, no brackets:
  `["Amount", "Region", "Order Date", "Profit Ratio", "Units", "Quantity", "Profit Ratio", "Segment"]`
  and `**Total fields:** 8`; `Threshold` and `Goal` still absent. Check the expected order against
  `COPIES_TWB` (`tests/schema_cases/schema_case.py`) before relying on it.
- `tests/tools/test_sample_fields.py` (sample copy via the `sample` fixture):
  - `test_list_fields_lists_each_field_once`: 4 rows for the untouched sample, names `Amount`,
    `Product`, `Region`, `Order Date` in any order, each with a role (`measure` for `Amount`,
    `dimension` for the others), no `demo.csv` / `table` row; after `tableau_hide_field` on
    `Product`, still 4 rows and `Product` comes first.
  - `test_list_fields_keeps_calculated_field_with_same_shown_name`: add a calculated field captioned
    `Amount` with `field_organization.tableau_add_table_calculation`
    (`field_name="Amount"`, `formula="RUNNING_SUM(SUM([Amount]))"`) → 5 rows, `Amount` shown twice.
    Use this tool, not `tableau_add_calculated_field`: that one refuses a name a raw column already
    has, while this one only checks the captions of direct columns.

Slow or integration tests exercising this step: none.
