# Step 2: copies of the field get the new formula and datatype

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_2.md`) of issue
#116. Step 1 added `tableau_modify_calculated_field`. Write the tests first, then the code. One
commit.

## WHERE

- `src/tableau_local_mcp/tools/calc_fields.py`: `tableau_modify_calculated_field`, after the
  field's own `formula` / `datatype` are set and before `_store_workbook`
- Import `_dependency_copies` from `tableau_local_mcp.xml_helpers`

## WHAT

No new function: a loop of a few lines in the tool, the same approach as `_update_copies` in
`tools/parameters.py`.

## HOW

`_dependency_copies(root, ds.get("name", ""), col.get("name", ""))` finds the copies in sheets,
other datasources, dashboards, actions, shared views and stories, and skips story-point
`<currentDeltas>` / `<capturedDeltas>`. It matches by datasource and internal name, so a field
of the same name in another datasource is never touched. Only `formula` and `datatype` change in
a copy; copies differ on purpose in other settings.

## ALGORITHM

```
for copy in _dependency_copies(root, ds_name, internal_name):
    copy_calc = copy.find("calculation")
    if copy_calc is not None: copy_calc.set("formula", resolved)
    if params.new_datatype is not None: copy.set("datatype", params.new_datatype)
```

## DATA

Reply unchanged.

## TESTS

New `tests/tools/test_calc_field_modify_copies.py`:

- The copy in a sheet's `<datasource-dependencies>` gets the new formula.
- A copy outside a sheet (a dashboard's or another datasource's `<datasource-dependencies>`)
  gets the new formula.
- A copy without `<calculation>` gets no `<calculation>`; with `new_datatype` it gets the new
  datatype; every copy gets it.
- A copy inside a story point's `<currentDeltas>` stays unchanged.
- A second datasource with a calculated field of the same internal name: that field and its
  copies stay unchanged.
- The same formula as before still refreshes an outdated copy.
- After save, `check_workbook(path, SAMPLE) == []` for the sheet case.

Slow or integration tests: none.
