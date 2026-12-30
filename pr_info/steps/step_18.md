# Step 18 (E4): other input words and values; inputs without effect go

**LLM prompt:** Read `pr_info/steps/summary.md`, issue #245 "Parameters — Other words",
"In many tools" (`cols`) and "Inputs without effect go", and this file. Implement step 18
only: change the tests, then the code, then make every check pass. One commit.

## WHERE

Input models and their reads in `src/tableau_local_mcp/tools/`, `checks/report.py`
hints, texts naming the inputs, `vulture_whitelist.py`, tests.

## WHAT

| Today | Tool | New |
|---|---|---|
| `encoding_type` | `add_mark_property`, `remove_mark_property` | `mark_property` |
| `legend_type` | `modify_legend` | `mark_property` |
| `measure_1_mark`, `measure_2_mark` | `create_combo_chart` | `measure_1_mark_type`, `measure_2_mark_type` |
| `measure_filter` | `create_worksheet` | `measure_values` |
| `cols`, `add_cols`, `cols_position` | any tool left with them | `columns`, `add_columns`, `columns_position` |
| `geo_role` | `modify_field` | `geographic_role` |
| `row_totals`, `col_totals` | `add_totals` | `row_grand_totals`, `column_grand_totals` |
| `font_family`, `header_font_family`, `text_color` | `modify_workbook_format` | `font_name`, `header_font_name`, `font_color` |
| `mark_transparency` | `modify_worksheet_format` | `mark_opacity` (same number) |
| `activation` values | `add_action` | `hover`, `select`, `menu` |
| `domain_type` (`all`, `list`, `range`) | `add_parameter` | `allowable_values` |
| `allowed_values` | `add_parameter` | `values` |

Inputs that go: `theme_name` in `modify_workbook_format` (and its
`vulture_whitelist.py` entry), `role` in `modify_folder`.

Hints `tooltip-dimension` and `tooltip-unsupported` say `mark_property='tooltip'`.

## ALGORITHM

```
per row: rename field (values: map the new words to the XML values in one dict)
search the old names in src/, tests/, docs/ → none left as an input name or value
```

## DATA

Schemas and the words of `activation` / `allowable_values`; the snapshots regenerate.

## TESTS

- Change the calls in the tests of these tools (`tests/tools/test_encodings.py`,
  `test_encoding_legends.py`, `test_worksheets_combo.py`, `test_worksheets_create.py`,
  `test_field_properties.py`, `test_annotations.py`, `test_themes.py`,
  `test_formatting*.py`, `test_actions*.py`, `test_parameters*.py`, `tests/checks/`).
- Add: an old value (`activation='on-select'`) and an old name refused.
- Slow/integration: `tests/test_mcp_client.py`.
