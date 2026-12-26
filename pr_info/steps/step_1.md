# Step 1: `tableau_convert_field_role` sets the type from the datatype

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_1.md`) of issue #95.
Write the tests first, then the code, and make all checks pass. This step is one commit.

This step works on fields that already have their own `<column>`; the tool still answers
"not found" for fields stored only in the connection until step 2.

## WHERE

- `src/tableau_local_mcp/xml_helpers.py`: add `_dimension_type`; `_field_column` uses it.
- `src/tableau_local_mcp/tools/field_properties.py`: type in `tableau_convert_field_role`.
- `docs/architecture/architecture.md`: `xml_helpers.py` bullet.

## WHAT

```python
# xml_helpers.py
def _dimension_type(datatype: str) -> str: ...
```

## HOW

- `_dimension_type` sits next to `_field_column`. Docstring: the type Tableau gives a dimension of
  this datatype.
- `_field_column`: the dimension branch uses `_dimension_type(datatype)`; its results don't change
  (numbers are measures there).
- `tableau_convert_field_role`: `type` = `quantitative` for a measure, else
  `_dimension_type(col.get("datatype", "string"))`. Import `_dimension_type` from `xml_helpers`.
- `architecture.md`, `xml_helpers.py` bullet: mention `_dimension_type` (type of a dimension from
  the datatype).

## ALGORITHM

```python
def _dimension_type(datatype):
    return "ordinal" if datatype in ("date", "datetime", "real", "integer") else "nominal"

# tableau_convert_field_role
col.set("type", "quantitative" if new_role == "measure"
        else _dimension_type(col.get("datatype", "string")))
```

## DATA

- `_dimension_type("integer")`, `("real")`, `("date")`, `("datetime")` → `"ordinal"`;
  `("string")`, `("boolean")` → `"nominal"`.
- Converting `Amount` (`real`) of `BASE_TWB` to a dimension gives `type='ordinal'`, `Order Date`
  (`date`) stays `ordinal` instead of becoming `nominal`; reply text unchanged.

## TESTS

Write or change:

- `tests/test_xml_helpers.py`: `test_dimension_type`, parametrized: `integer`, `real`, `date`,
  `datetime` → `ordinal`; `string`, `boolean` → `nominal`. The existing `_field_column` tests stay
  green unchanged.
- `tests/schema_cases/cases_datasource.py`:
  - case `convert_field_role-to_dimension` (`Amount`) expects `@type='ordinal'` instead of
    `@type='nominal'`;
  - new case `convert_field_role-date-to_dimension`: `field_name="Order Date"`,
    `new_role="dimension"`, xpath
    `{_SALES}/column[@name='[Order Date]'][@role='dimension'][@type='ordinal']`.

Slow or integration tests exercising this step: none.
