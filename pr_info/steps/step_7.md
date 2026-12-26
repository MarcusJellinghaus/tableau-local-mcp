# Step 7: One test per place — datasource places

## LLM prompt

Read `pr_info/steps/summary.md`, `pr_info/steps/step_6.md` and this file. Implement
step 7 only: add a parametrised test with one field in each datasource place below to
`tests/test_field_uses_places.py`, each workbook valid against the schema, and the
fixes to `_PLACES` / the owner rules in `src/tableau_local_mcp/field_uses.py` that the
cases show. Write the tests first, then the fixes. One commit.

## WHERE

- `tests/test_field_uses_places.py`
- `src/tableau_local_mcp/field_uses.py` (labels and rules only)

## WHAT

```python
DATASOURCE_PLACES: list[_Place]

@pytest.mark.parametrize("case", DATASOURCE_PLACES, ids=lambda c: c.id)
def test_datasource_place_is_found(write_twb, schema_errors, case: _Place) -> None: ...
```

Reuses `_Place` and `_check_place` from step 6.

## HOW

As step 6: `BASE_TWB`, `_replace_once`, snippets from `twb_2026.3.0.xsd`. If the XSD
has no element for one of the places below, write one line to `pr_info/.blocked.txt`
and stop.

## Places (hand-built workbooks, one each)

calculated field, bin, bin size parameter, group, set, datasource filter, extract
filter, relationship, default sort (describes), default sort `using` (use), default
colours (describes), parameter bound to a field, hierarchy (organised in), folder
(organised in), custom SQL parameter, datasource action.

Fixes these cases may need: owner kinds of datasource children (bin, group, set,
parameter), `<extract>` filter label, default-sort and default-colour roles, the
custom SQL rule.

## ALGORITHM

`test_datasource_place_is_found` calls `_check_place(write_twb, schema_errors, case)`.

## DATA

None beyond the test cases.

## TESTS

`tests/test_field_uses_places.py`: `test_datasource_place_is_found` (about 16 cases).
Slow or integration tests: none.
