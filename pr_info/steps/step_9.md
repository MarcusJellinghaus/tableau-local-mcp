# Step 9: Calculations and field properties

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_9.md`):
add `_check_formula` to `xml_helpers.py`, and convert `tools/calc_fields.py`,
`field_organization.py`, `field_properties.py` and `field_dependencies.py` following the
routine in the summary. Write the tests first. One commit.

## WHERE

- `src/tableau_local_mcp/xml_helpers.py` — new `_check_formula`
- `src/tableau_local_mcp/tools/calc_fields.py`, `field_organization.py`,
  `field_properties.py`, `field_dependencies.py`
- `tests/test_xml_helpers.py`, `tests/tools/test_calc_fields.py`,
  `test_field_organization.py`, `test_field_properties.py`, `test_field_dependencies.py`,
  `tests/test_failed_calls.py` (row `control_char`), `tests/test_tool_failures.py`; new
  `tests/tools/test_field_organization_failures.py` if `test_field_organization.py`
  would pass 600 lines

## WHAT

```python
def _check_formula(formula: str) -> None:
    """Refuse a formula with a character XML can't hold (control characters other than tab, LF, CR).

    Raises:
        ToolFailure: Naming the character as \\uXXXX and its position.
    """
```

- Called first in `tableau_add_calculated_field` (`calc_fields`) and
  `tableau_add_table_calculation` (`field_organization`). Step 13 adds the call to
  `tableau_add_reference_line`.
- Routine in the four modules. "A field named '…' already exists…" and "Field '…' already
  exists." → raise (used name).
- Normal replies stay: "No calculated fields found in datasource…", aliases already
  absent, `tableau_get_field_dependencies` without references.

## HOW

`_check_formula` sits beside the other shared lookups in `xml_helpers` (lowest layer,
no new imports besides `ToolFailure`). The message hints at the usual cause: a regex
`\b` escaped once in JSON arrives as a backspace.

## ALGORITHM

```
for i, ch in enumerate(formula):
    if ord(ch) < 0x20 and ch not in "\t\n\r":
        raise ToolFailure(f"The formula holds the control character \\u{ord(ch):04x} "
                          f"at position {i + 1}; XML can't store it. ...")
```

## DATA

None.

## TESTS

- `tests/test_xml_helpers.py`: `_check_formula` accepts tab/LF/CR, refuses `\b` and
  `\x00`.
- `tests/tools/test_calc_fields.py`, `test_field_organization.py`: a formula with `\b`
  → `ToolFailure` naming `\u0008`.
- Routine for the four tool test files; a test that "aliases already absent" stays a
  normal reply.
- `tests/test_failed_calls.py`: row `control_char` now raises (covered by the step 2
  helper).
- `tests/test_tool_failures.py`: remove the four modules; one row each.

Slow or integration tests: none.
