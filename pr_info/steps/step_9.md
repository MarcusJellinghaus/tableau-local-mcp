# Step 9: One test per place — dashboard, story and workbook places

## LLM prompt

Read `pr_info/steps/summary.md`, `pr_info/steps/step_7.md` and this file. Implement
step 9 only: add a parametrised test with one field in each dashboard, story and
workbook place below to `tests/test_field_uses_places_workbook.py`, each workbook valid against
the schema, and the fixes to `_PLACES` / the owner rules in
`src/tableau_local_mcp/field_uses.py` that the cases show. Write the tests first, then
the fixes. One commit.

## WHERE

- New: `tests/test_field_uses_places_workbook.py`
- `src/tableau_local_mcp/field_uses.py` (labels and rules only; the "File size" split
  of `summary.md` if it crosses 600 lines)

## WHAT

```python
WORKBOOK_PLACES: list[_Place]

@pytest.mark.parametrize("case", WORKBOOK_PLACES, ids=lambda c: c.id)
def test_workbook_place_is_found(write_twb, schema_errors, case: _Place) -> None: ...
```

Imports `_Place` and `_check_place` from `tests/field_uses_place_case.py` (step 7).

## HOW

As step 7: `BASE_TWB`, `_replace_once`, snippets from `twb_2026.3.0.xsd`. If the XSD
has no element for one of the places below, write one line to `pr_info/.blocked.txt`
and stop.

## Places (hand-built workbooks, one each)

dashboard text, filter card, parameter control, story filter card, shared filter,
filter action, highlight action (`field-captions`), URL action placeholder, parameter
action, set action.

Fixes these cases may need: zone `type-v2` labels, story owner, caption references of
highlight and URL actions, owner `set` for `target-group`.

## ALGORITHM

`test_workbook_place_is_found` calls `_check_place(write_twb, schema_errors, case)`.

## DATA

None beyond the test cases.

## TESTS

`tests/test_field_uses_places_workbook.py`: `test_workbook_place_is_found` (about 10
cases).
Slow or integration tests: none.
