# Step 5: Bin size

## LLM prompt

> Read `pr_info/steps/summary.md` and `pr_info/steps/step_5.md`. Steps 1 to 4 are done.
> Implement only this step, tests first. Keep the change minimal and leave all project checks
> passing.

## WHERE

- `tools/field_properties.py`, `field_removal.py` (`_hint`)
- Docs: `README.md`, `architecture.md`, `docs/workbook-structure.md` (row "Bin"; remove the
  `**Bin:** changing the bin size.` bullet under "What has no tool yet"),
  `tests/LLM_TEST_PLAN.md` (case SET-13 "use ranges of 250 instead of 500", with setup,
  coverage table)

## WHAT

```python
# SetFieldPropertiesInput gains
bin_size: float | None = Field(default=None, gt=0, description="New size of a bin")

def _set_bin_size(root, ds, col, size: float) -> tuple[str, list[str]]  # change, notes
```

## HOW

- Add `bin_size` to `_PROPERTIES` and to the tool's `description`.
- Whole numbers are written without decimals (as `add_bin` does).
- Write `size` on the column and every `_dependency_copies` copy. Name, caption, folder and
  uses stay.
- Filters, colours, sorts and sets that list single bin values are left unchanged; name their
  owners from `value_places._value_places`.
- `_hint`: a bin used only by formulas points to `modify_field(bin_size=…)`.

## ALGORITHM

```
refuse: not finite; calculation class is not "bin"
size-parameter set → refuse, naming the parameter's caption and modify_parameter
old = calc.get("size") or "(not set)"
write size on column and copies
if changed: notes = owners of _value_places
```

## DATA

Change part `bin size 500 → 250`; note `Still list old bin values: sheet 'P' (filter), ….`

## TESTS

`tests/tools/test_bin_size.py` (new): a bin used on a sheet, as colour and in a filter keeps
name and uses; copies updated; decimals; a bin without size gets one; non-bin and parameter
bin refused (prepared XML); places named; unchanged size.
`tests/test_field_removal_refusal.py` for the hint. Schema and reply cases; snapshots.
Slow or integration tests: none.
