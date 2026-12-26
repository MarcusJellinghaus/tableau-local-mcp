# Step 18: groups and bins

## LLM prompt

Read `pr_info/steps/summary.md`, then this file. Implement step 18 only: cases and tests first,
then the code, until they and all project checks pass. Make exactly one commit.

## WHERE

- `src/tableau_local_mcp/tools/groups_bins.py` (`tableau_add_group`, `tableau_add_bin`)
- `src/tableau_local_mcp/tools/field_dependencies.py` (the `column` of a `categorical-bin`)
- Tests: `tests/schema_cases/cases_datasource.py`, `tests/tools/test_groups_bins.py` (new),
  `tests/tools/test_field_dependencies.py`

## WHAT

Both tools resolve `field_name` with `_find_column_in_ds(ds, field_name, ignore_case=True)`:
unknown → `Error: Field '…' not found in datasource '…'.`; the internal name (`[Region]`, not
the caption) is written.

Group (TK), one `<column>` and no `<group>`:

```xml
<column caption='Region Groups' datatype='string' name='[Region Groups]' role='dimension' type='nominal'>
  <calculation class='categorical-bin' column='[Region]' new-bin='true'>
    <bin value='"North"'><value>"East"</value><value>"West"</value></bin>
  </calculation>
</column>
```

Bin: `formula='[<internal name>]'` instead of the caption.

## HOW

- Duplicate check of `tableau_add_group` looks at column captions (no `<group>` any more).
- Member and bin values are written with plain double quotes; lxml escapes them on write.
- `tableau_get_field_dependencies`: in the calculated-fields loop a calculation without
  `formula` uses its `column` attribute, so a group is listed as referencing its field.

## ALGORITHM (group)

```
src = _find_column_in_ds(ds, field_name, ignore_case=True) or error
col = _insert_in_ds_order(ds, "column"); set caption, datatype='string', name, role, type
calc = SubElement(col, "calculation", {"class": "categorical-bin", "column": src.get("name"), "new-bin": "true"})
for label, members in groups.items():
    b = SubElement(calc, "bin", value=f'"{label}"'); for m in members: SubElement(b, "value").text = f'"{m}"'
```

## DATA

Replies as today; the Field line shows the resolved caption.

## TESTS

- Cases: group on `region` (lower case input) — xpath
  `//column[@caption='G']/calculation[@column='[Region]']/bin[@value='"North"']/value`;
  bin on Amount.
- `test_groups_bins.py`: unknown field → `Error` for both tools; the group writes no `<group>`.
- `test_field_dependencies.py`: the group is reported for Region.
- `tests/test_failed_calls.py` cases `group` and `bin` still pass.
- Slow / integration tests: none.

If the schema rejects `<bin>` inside the `categorical-bin` calculation, write one line to
`pr_info/.blocked.txt` and stop.
