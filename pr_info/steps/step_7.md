# Step 7: One test per place — sheet places

## LLM prompt

Read `pr_info/steps/summary.md` and this file. Implement step 7 only: a parametrised
test with one field in each sheet place below, each workbook valid against the schema,
and the fixes to `_PLACES` / the owner rules in `src/tableau_local_mcp/field_uses.py`
that the cases show. Write the tests first, then the fixes. One commit.

## WHERE

- New: `tests/field_uses_place_case.py` (`_Place`, `_check_place`; no tests)
- New: `tests/test_field_uses_places_sheet.py`
- `src/tableau_local_mcp/field_uses.py` (labels and rules only; the "File size" split
  of `summary.md` if it crosses 600 lines)

## WHAT

```python
@dataclass(frozen=True)
class _Place:
    id: str
    edit: Callable[[str], str]        # changes BASE_TWB text with _replace_once
    field: tuple[str, str]            # (ds name, stored name) searched
    expected: tuple[str, str, str, str]   # (role, kind, name, place)

SHEET_PLACES: list[_Place]

@pytest.mark.parametrize("case", SHEET_PLACES, ids=lambda c: c.id)
def test_sheet_place_is_found(write_twb, schema_errors, case: _Place) -> None: ...
```

`_Place` and a shared `_check_place(write_twb, schema_errors, case)` helper are defined
once in `tests/field_uses_place_case.py`; `SHEET_PLACES` and the test are in
`tests/test_field_uses_places_sheet.py`. Steps 8 and 9 import both from the case module
and put their cases in their own test files.

## HOW

Start from `BASE_TWB` (`tests/schema_cases/schema_case.py`, version 26.3) and
`_replace_once`. Parse with `_parse_workbook`, assert `schema_errors(path) == []`, then
`expected` in `[(u.role, u.kind, u.name, u.place) for u in _find_uses(...)]`. Build
each snippet from `twb_2026.3.0.xsd`. If the XSD has no element for one of the places
below, write one line to `pr_info/.blocked.txt` and stop.

## Places (hand-built workbooks, one each)

rows, columns, pages, color, size, shape, label, detail, tooltip, path, angle, filter,
filter box (`slices`), Measure Names filter (with and without `[Multiple Values]`),
Measure Values without filter, sort column, sort `using`, manual sort, Top N, reference
line, title, tooltip text, label text, annotation, subtotals, colours (describes),
number format (describes), table calculation addressing, blending.

Fixes these cases may need: encoding labels in `_ENCODINGS`, sheet tags in `_PLACES`,
the context datasource of a secondary (blended) datasource.

## ALGORITHM

```
_check_place: text = case.edit(BASE_TWB); path = write_twb(text); root = _parse_workbook(str(path)).getroot()
assert schema_errors(path) == []
ds, elem = the datasource and element case.field names
assert case.expected in [(u.role, u.kind, u.name, u.place) for u in _find_uses(root, ds, elem)]
```

## DATA

None beyond the test cases.

## TESTS

`tests/test_field_uses_places_sheet.py`: `test_sheet_place_is_found` (about 30 cases).
Slow or integration tests: none.
