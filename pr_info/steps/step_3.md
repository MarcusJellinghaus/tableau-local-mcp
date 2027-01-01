# Step 3: `modify_group`: rename and remove labels

## LLM prompt

> Read `pr_info/steps/summary.md` and `pr_info/steps/step_3.md`. Steps 1 and 2 are done.
> Implement only this step, tests first. Keep the change minimal and leave all project checks
> passing. A missed place is not noticed by the schema or the checker, so test each one.

## WHERE

- New `src/tableau_local_mcp/value_places.py`; `.importlinter`: own layer between
  `field_removal` and `action_describe | field_uses`.
- Move `_own_datasource` from `field_removal.py` to `value_places.py` and import it there.
- `tools/groups_bins.py`, `describe/field_parts.py`, `field_removal.py` (`_hint`)
- Docs: `README.md` (count 68), `architecture.md`, `docs/workbook-structure.md` (row "Group"),
  `tests/LLM_TEST_PLAN.md` coverage table

## WHAT

```python
# value_places.py
@dataclass(frozen=True)
class _Place:
    elem: etree._Element   # holds the value
    attr: str              # "member", "from", "to", "key"; "" = text
    kind: str              # "filter", "set", "colour", "sort", "nested group", "alias"
    owner: str             # "sheet 'P'", "data source 'Sales'", "set 'S'" …

def _value_places(root, ds, col) -> list[_Place]
def _follow_labels(root, ds, col, labels: dict[str, str | None]) -> list[str]  # cleaned owners
def _formulas_naming(root, ds, col, labels: list[str]) -> list[str]            # captions

# tools/groups_bins.py
class ModifyGroupInput(ToolInput):
    file_path, data_source_name, field_name
    rename_groups: dict[str, str] | None   # {old: new}
    remove_groups: list[str] | None
async def modify_group(params: ModifyGroupInput) -> str
```

## HOW

- `destructive=True, idempotent=True`. The column must pass `field_lookup._is_group`.
- A field is matched with `field_reading._resolve_chain`, never by comparing text. Values are
  compared bare with `set_xml._member_value`. Story-point deltas are skipped.
- Places:
  1. `<groupfilter level=G>` `member` / `from` / `to`: sheet, data source, shared-view and
     extract filters, and sets
  2. `<encoding field=G>` `map/bucket` (sheet and data source styles)
  3. `dictionary/bucket` of an element with `column=G` (`manual-sort`, `sort`)
  4. `bin/value` of a group whose `calculation column` is G
  5. `aliases/alias key` on the column and its copies
- Copies (`_dependency_copies`): replace `<calculation>` and `<aliases>` with deep copies.
  Do this for the edited group and for every nested group whose `bin/value` was renamed,
  removed or cascaded, at every cascade level.
- The bin attribute `default-name='false'` on a renamed label; other bins untouched.
- `default` on the calculation is a label ("Other"): rename changes it, remove deletes it.
- Formulas are never rewritten.
- `_hint`: a group used only by formulas points to `modify_group`.
- `_detail_lines`: `group Other: all other values` when `default` is set.

## ALGORITHM

```
refuse: nothing given; unknown label (bins or default); blank or existing new name;
        two renames to one name; label both renamed and removed
edit bins / default in place → labels = {old: new} | {removed: None}
_follow_labels(...) ; sync copies ; store

_follow_labels per place:
  from/to names an affected label → refuse
  rename → write '"new"'
  remove groupfilter member: drop emptied unions upward;
      except losing its excluded part → the level-members ("all values", ui-enumeration all);
      anything else emptied → refuse (filter shows only it / set would be empty)
  remove bucket or alias: drop the emptied map / sort / aliases
  remove nested value: a nested label left empty → recurse with {label: None}
```

## DATA

`Changed group 'G'.` plus `Cleaned up 'Devices' in: …` and
`Formulas that still name 'Devices': …`.

## TESTS

Prepared XML for colours, `default` and shared filters.

- `tests/test_value_places.py` (new): each place is found and rewritten; story-point values
  and same-named values of other fields stay.
- `tests/tools/test_modify_group.py` (new): rename and remove on a group used on a sheet, as
  colour and in a filter; set, nested group (also cascade), alias, data source filter; range
  refused; filter with only that label refused; exclude filter becomes all values; set would
  be empty; two filters of one `filter-group` stay equal; copies updated, also those of
  nested groups at every cascade level (rename, remove, cascade); each input refusal
  leaves the workbook unchanged; formulas named; "Other" renamed and removed.
- `tests/tools/test_field_details.py`, `tests/test_field_removal_refusal.py`.
- Schema, reply and `test_failed_calls.py` cases; `EXPECTED_TOOL_COUNT = 68`; snapshots.
- Slow or integration tests: none.
