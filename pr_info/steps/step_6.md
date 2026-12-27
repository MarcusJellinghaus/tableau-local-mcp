# Step 6 — The field of a manual set in `tableau_list_sets` and the command `describe`

## LLM prompt

Read `pr_info/steps/summary.md` and this file, then implement step 6 only: tests first,
then the code, then make all checks pass. One commit.

## WHERE

- `src/tableau_local_mcp/describe/datasources.py` — `_set_info` (file at 530 lines: keep
  the change small)
- `src/tableau_local_mcp/tools/sets.py` — `_set_details` (file at 523 lines: keep the
  change small)
- `src/tableau_local_mcp/describe/markdown.py` — `_set_text`
- `docs/architecture/architecture.md` — if it describes what `SetInfo.field` holds
- `tests/tools/test_field_details.py`, `tests/describe/test_describe_markdown.py`
- `tests/description_snapshot.json` (regenerated)

## WHAT

No new function. `_set_info` fills `SetInfo.field` for a manual set, which today gets
`field=""`:

```python
members = _member_elems(s)
return SetInfo(
    **info,
    form="manual",
    members=[_member_value(m.get("member", "")) for m in members],
    mixed=form == "mixed",
    count="",
    field=members[0].get("level", "") if members else "",
    by_field="",
    size="",
)
```

`field` is the stored chain, as for a Top N set; "" for a set without members.

## HOW

- `tableau_list_sets` with `name`: `_set_details(s)` adds `field: <field>` after the
  first line for a manual set (`s.members is not None`) when `s.field` is not empty,
  shown as stored (`[Region]`, brackets kept), as `_set_line` already shows the field
  of a Top N set. The overview line (`_set_line`) is unchanged.
- Command: `_set_text` writes `manual, field <caption>` (and
  `manual, field <caption>, also holds ranges`) with
  `_unbracket(_shown_formula(root, ds, s.field))`, the same path it already uses for
  the field of a Top N set; plain `manual` when `s.field` is empty.
- Check the other readers of `SetInfo.field` (`find_references`): none may rely on it
  being "" for a manual set.
- Docstring of `tableau_list_sets`: "… shows every member and the field of a manual set".

## DATA

```
Region Set: manual, 2 members
field: [Region]
members (2): East, West
```

Command: `- Region Set: manual, field Region`

## TESTS

- `tests/tools/test_field_details.py`: a manual set made with `tableau_add_set` shows
  `field: [Region]` with `name`; a Top N set shows no `field:` line; the overview unchanged.
- `tests/describe/test_describe_markdown.py`: expected set lines gain `, field <caption>`;
  update every existing expectation with a manual set.
- Regenerate `tests/description_snapshot.json`, tool list under `TOOL_LIST_LIMIT`. The
  1,544-character budget is shared across epic #195; if the added words don't fit, stop
  and ask the owner instead of raising the limit.
- Slow / integration: `tests/test_tool_snapshot.py`, `tests/test_mcp_client.py`,
  `tests/describe/test_describe_command.py`.
