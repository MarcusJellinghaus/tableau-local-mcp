# Step 10 — Workbook check rules

Decision 11.

## LLM prompt

Read `pr_info/steps/summary.md` (design point 7) and this file. Implement step 10 only,
test first: write `tests/checks/test_check_field_forms.py`, then the rules. `checks/`
imports nothing else from the package. Commit once all checks pass.

## WHERE

- `src/tableau_local_mcp/checks/references.py`: new `field_form_findings`
- `src/tableau_local_mcp/checks/run.py`: call it in `check_root`
- `src/tableau_local_mcp/checks/report.py`: `HINTS` entry for the hidden-field kind

## WHAT

```python
def field_form_findings(root: etree._Element) -> list[Finding]:
    """Return hidden fields used on sheets, sets named like a field and groups behind none:."""
```

## HOW

Reuse `_sheet_refs` and `column_instances` from the same module. Three kinds:
- `hidden-field`, owner `worksheet '<name>'`: a reference of `_sheet_refs` (shelves,
  filters, sorts, encodings, pages, slices) whose field, read through the sheet's column
  instances or as named directly, is a `<column hidden='true'>` of its datasource. The
  measures the sheet shows through Measure Values count too: the quantitative column
  instances behind `[Multiple Values]` (as step 5, decision 3, counts them as direct
  uses). A grouped field's column, which only sits in the dependencies, is never a sheet reference,
  so it isn't reported. Hint: `tableau_hide_field with hidden=false`.
- `set-name`, owner `datasource '<caption>'`: a set (`group` with
  `user:ui-builder='filter-group'`) whose `name` equals a `<column>` name of the same
  datasource. No hint.
- `group-form`, owner `worksheet '<name>'`: a column instance whose `column` is a
  `<column>` of its datasource with `calculation class='categorical-bin'`. No hint.

All three have severity `problem`: Tableau shows an empty sheet or hides the set.

## ALGORITHM

```
for sheet: instances = column_instances([sheet])
    for kind, ref in _sheet_refs(sheet): ds, name = split(ref); base = instances.get((ds, name), f"[{name}]")
        if base is a hidden column of ds: finding hidden-field
    for each quantitative instance behind [Multiple Values] on the sheet: if its column is a hidden column of ds: finding hidden-field
    for (ds, name), column in instances: if column is a categorical-bin column of ds: finding group-form
for ds: for set in its filter-group groups: if set name in its column names: finding set-name
```

## DATA

`Finding("problem", kind, owner, message)`, e.g. `"[Product] is hidden but used on the sheet"`,
`"set [Region] has the name of a field"`, `"group [Region (group)] is used as [none:Region (group):nk]"`.

## TESTS

- New `tests/checks/test_check_field_forms.py`: each rule found once; a hidden measure
  that a sheet uses only through Measure Values → `hidden-field`; not reported: a
  hidden field used only as a group's grouped field, through a calculation, or in a set;
  a set named unlike every column; a group in the direct form.
- Existing samples that hold a set named like a field (e.g. the set `[Name]` in
  `tests/removal_samples.py`) and that schema cases or check tests run must add no new
  finding: rename the set in the sample, or keep the expectation where that test is about
  this case.
- Slow or integration tests: `tests/schema_cases/`, `tests/checks/`,
  `tests/tools/test_workbook_check_tool.py`.
