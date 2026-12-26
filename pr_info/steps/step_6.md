# Step 6: `tableau_list_sets`: one line per set, all members with `name`

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_6.md`). Implement
> step 6 only:
> 1. Write the tests.
> 2. Rewrite the reply of `tableau_list_sets`: one line per set, and for `name` the full
>    details with every member.
> 3. Update the old Markdown tests, the docstring and `README.md`, and add a row to
>    `tests/tools/test_reply_sizes.py`.
>
> Finish with all checks passing and one commit.

## WHERE

- Modified: `src/tableau_local_mcp/tools/sets.py` (548 lines: the new code replaces the
  old branches and must keep the file below 600 lines; if it doesn't, put `_set_line` into
  `set_xml.py`)
- New: `tests/tools/test_sets_compact.py`
- Modified: `tests/tools/test_sets.py` and other tests asserting `# Sets in` or
  `**Members`; `tests/tools/test_reply_sizes.py`; `README.md`

## WHAT

```python
def _set_line(s: etree._Element) -> str: ...      # the set's caption and what it is, in one line
def _set_details(s: etree._Element) -> str: ...   # _set_line plus the members, all of them
```

## HOW

- The existing reading stays: `_set_form`, `_member_elems`, `_member_value`, the Top N
  and bucket lookups.
- `set_xml._names` is no longer used here; the members go through `reply_stop._wrap`.
- The set caption stays the identifier: `tableau_modify_set` / `tableau_remove_set` take
  it.

## ALGORITHM

```
sets = _sets(ds); none -> "No sets found in datasource '<ds>'."
if name: matches by _matches(name, caption, internal name); no match -> normal reply
    return _fit([_set_details(s) for matches], head=..., hint="name")
return _fit([_set_line(s) for sets], head=f"{ds}: {len(sets)} sets", hint="name")
```

## DATA

- manual: `Top Customers: manual, 12 members` (`, also holds ranges` for a mixed set);
- Top N: `Best Regions: top 10 of [Region] by SUM([Sales])`;
- bucket: `Amount Set: bin of [Amount], size 100`;
- other: `X: <function>`.

Details: the line, then `_wrap("members", values)` with every member, plus "change it
with new_members" for a mixed set, as today.

## TESTS

`tests/tools/test_sets_compact.py`:
- the overview names every set;
- the details of a manual set with more than 10 members show all of them;
- `name` narrowing, several matches, no match;
- the caption shown is accepted by `tableau_remove_set`;
- above the stopping point (many sets): ends after a complete line, `filter by name`.

Add the `tableau_list_sets` row to `tests/tools/test_reply_sizes.py`.

Slow or integration tests: none.
