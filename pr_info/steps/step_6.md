# Step 6: One test per place

## LLM prompt

Read `pr_info/steps/summary.md` and this file. Implement step 6 only: a parametrised
test with one field in each place below, each workbook valid against the schema, and
the fixes to `_PLACES` / the owner rules in `src/tableau_local_mcp/field_uses.py` that
the cases show. Write the tests first, then the fixes. One commit.

## WHERE

- New: `tests/tools/test_field_uses_places.py`
- `src/tableau_local_mcp/field_uses.py` (labels and rules only)

## WHAT

```python
@dataclass(frozen=True)
class _Place:
    id: str
    edit: Callable[[str], str]        # changes BASE_TWB text with _replace_once
    field: tuple[str, str]            # (ds name, stored name) searched
    expected: tuple[str, str, str, str]   # (role, kind, name, place)

def test_place_is_found(write_twb, schema_errors, case: _Place) -> None: ...
```

## HOW

Start from `BASE_TWB` (`tests/schema_cases/schema_case.py`, version 26.3) and
`_replace_once`. Parse with `_parse_workbook`, assert `schema_errors(path) == []`, then
`expected` in `[(u.role, u.kind, u.name, u.place) for u in _find_uses(...)]`. Build
each snippet from `twb_2026.3.0.xsd`. If the XSD has no element for one of the places
below, write one line to `pr_info/.blocked.txt` and stop. If the module goes past 600
lines, move `_PLACES`, `_ENCODINGS` and the owner rules to a new module of plain XML
rules in the lowest layer (`.importlinter`, architecture doc).

## Places

Sheet: rows, columns, pages, color, size, shape, label, detail, tooltip, path, angle,
filter, filter box (`slices`), Measure Names filter, Measure Values without filter, sort
column, sort `using`, manual sort, Top N, reference line, title, tooltip text, label
text, annotation, subtotals, colours (describes), number format (describes), table
calculation addressing, blending.

Datasource: calculated field, bin, bin size parameter, group, set, datasource filter,
extract filter, relationship, default sort (describes), default sort `using` (use),
default colours (describes), parameter bound to a field, hierarchy (organised in),
folder (organised in), custom SQL parameter, datasource action.

Dashboard, story and workbook: dashboard text, filter card, parameter control, story
filter card, shared filter, filter action, highlight action (`field-captions`), URL
action placeholder, parameter action, set action.

## ALGORITHM

```
for case: text = case.edit(BASE_TWB); path = write_twb(text); root = _parse_workbook(str(path)).getroot()
assert schema_errors(path) == []
ds, elem = the datasource and element case.field names
assert case.expected in [(u.role, u.kind, u.name, u.place) for u in _find_uses(root, ds, elem)]
```

## DATA

None beyond the test cases.

## TESTS

`tests/tools/test_field_uses_places.py` (about 55 cases). Slow or integration tests:
none.
