# Step 4: `modify_group`: move and remove members

## LLM prompt

> Read `pr_info/steps/summary.md` and `pr_info/steps/step_4.md`. Steps 1 to 3 are done.
> Implement only this step, tests first. Keep the change minimal and leave all project checks
> passing.

## WHERE

- `tools/groups_bins.py`
- Docs: `README.md`, `docs/workbook-structure.md` (row "Group"; under "What has no tool
  yet", `**Group, bin:** changing the members or the bin size.` becomes
  `**Bin:** changing the bin size.`), `tests/LLM_TEST_PLAN.md`
  (case SET-12 "move Gizmo from Devices to Other", with setup in `llm_test_setups.py`,
  coverage table)

## WHAT

```python
# ModifyGroupInput gains
move_members: dict[str, list[str]] | None    # {label: [members]}, creates a missing label
remove_members: list[str] | None

def _take_out(calc: etree._Element, member: str) -> list[str]: ...  # labels it left
```

## HOW

- Only the changes are given, never the whole mapping. Members are not checked against data.
- Compare bare (`_member_value`); write with `value_keys._value_key(member, datatype)` of the
  source field (`calculation column`); `%null%` stays unquoted.
- A moved member leaves **all** other bins. A member already only in the target is not
  touched, so a repeated call changes nothing.
- Target equal to `default`: take the member out, add no bin.
- Order: renames, then `remove_groups`, then moves and member removals.

## ALGORITHM

```
refuse: a member in two move lists, or in move and remove; target that is an old name of a
        rename or is in remove_groups; blank label
full = labels that hold a member before
apply moves (creating bins) and removals
for label in full now empty: remove its bin; labels[original name] = None
then the step 3 path: _follow_labels, sync copies, store
```

An emptied label follows the same clean-up and refusals as a removed one. A label that was
already empty and is not touched stays. A label emptied and refilled in one call stays.

## DATA

Reply notes, kept apart so that a typo is visible:
`Moved from Devices: Gizmo.` · `Added, was in no group: Gizmoo.` (with "Other":
`was in no group (shown under Other)`) · `Removed from Devices: …` ·
`In no group: …` for a removal that found nothing · `Removed empty group(s): …`.

## TESTS

`tests/tools/test_modify_group.py`: move, move to a new label, remove; member in two bins;
last member moved away (clean-up and a refusal); already-empty label stays; number, date and
`%null%` members; group with `default` (move to Other, move out of Other, no second Other);
rename plus move into the new name; each contradiction; second identical call unchanged.
A move and a removal on a group used on a sheet, as colour and in a filter: the sheet keeps
its uses, and the `<column>` copies in `<datasource-dependencies>` get the new members
(also the copies of a changed nested group).
Schema and reply cases; snapshots.
Slow or integration tests: none.
