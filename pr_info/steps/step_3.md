# Step 3: `formula_fields.py` — names of new fields and `_prepare_new_field`

## LLM prompt

> Read `pr_info/steps/summary.md` and issue #97 (section "Names of new fields"). Implement
> step 3 as described in `pr_info/steps/step_3.md`: tests first, then the code. The add tools
> are wired in steps 4 and 5. One commit.

## WHERE

- Modify: `src/tableau_local_mcp/formula_fields.py`, `src/tableau_local_mcp/tools/calc_fields.py`
- Modify: `tests/test_formula_fields.py`

## WHAT

```python
def _sanitize_field_name(name: str) -> str:  # moved unchanged from tools/calc_fields.py

def _unique_internal_name(ds: etree._Element, display: str) -> str: ...

def _check_new_field_name(ds: etree._Element, name: str, ds_caption: str) -> str:
    """Return the name without outer spaces; ToolFailure if blank or already used."""

@dataclass(frozen=True)
class _NewField:
    caption: str
    internal_name: str
    formula: str
    warnings: list[str]

def _prepare_new_field(
    root: etree._Element, ds: etree._Element, ds_caption: str, name: str, formula: str
) -> _NewField: ...
```

## HOW

- `tools/calc_fields.py`: delete `_sanitize_field_name`, import it from `formula_fields`
  (the add tool still calls it until step 4). Remove the now unused `re` import.
- All three functions use `_known_fields(ds)` from step 2: fields, `<connection>` columns,
  groups, sets and local names.

## ALGORITHM

```
_unique_internal_name: base = _sanitize_field_name(display)[1:-1]; taken = {f.name.lower()}
                       candidate = f"[{base}]"; n = 2
                       while candidate.lower() in taken: candidate = f"[{base}_{n}]"; n += 1
_check_new_field_name: clean = name.strip(); blank -> "A field name can't be blank."
                       used = any(clean.lower() in (f.caption.lower(), _unbracket(f.name).lower()))
                       used -> "A field named '{clean}' already exists in datasource '{ds_caption}'.
                               Use a different name or remove the existing field first with
                               tableau_remove_calculated_field."
_prepare_new_field:    clean = check name; formula, warnings = _resolve_formula(...);
                       return _NewField(clean, _unique_internal_name(ds, clean), formula, warnings)
```

`_prepare_new_field` runs before the column is inserted, so a field can't refer to itself and
an error changes nothing.

## DATA

- `"Größe"` → `[Calculation_Gr__e]`; then `"Grüße"` → `[Calculation_Gr__e_2]`
- `"A+B"` then `"A-B"` → `[Calculation_A_B]`, `[Calculation_A_B_2]`
- A name taken only in another case (`[calculation_x]`) still counts as taken.

## TESTS

- `tests/test_formula_fields.py`:
  - numbering `_2`, `_3`; comparison ignores case; groups and local names count as taken
  - a removed field's name is free again (same name after remove + add)
  - name check: blank, spaces only, outer spaces removed, used by a raw field, a set, a group,
    a calculated field; case-insensitive; a field only copied in `<datasource-dependencies>`
    is not taken
  - `_prepare_new_field` returns caption, internal name, resolved formula and warnings, and
    raises before anything is changed
- Existing `tests/tools/test_calc_fields.py` stays green.
- Slow / integration tests: none.
