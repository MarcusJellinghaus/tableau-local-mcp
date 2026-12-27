# Step 6 — The field of a manual set in `tableau_list_sets` and the command `describe`

## LLM prompt

Read `pr_info/steps/summary.md` and this file, then implement step 6 only: tests first,
then the code, then make all checks pass. One commit.

## WHERE

- `src/tableau_local_mcp/describe/field_parts.py` — new `_set_field`
- `src/tableau_local_mcp/tools/sets.py` — `tableau_list_sets`, `_set_details` (file at
  523 lines: keep the change small)
- `src/tableau_local_mcp/describe/markdown.py` — `_set_text`, `_set_lines`
- `docs/architecture/architecture.md` — `describe/field_parts.py` sentence
- `tests/tools/test_field_details.py`, `tests/describe/test_describe_markdown.py`
- `tests/description_snapshot.json` (regenerated)

## WHAT

```python
def _set_field(root: etree._Element, ds: etree._Element, group: etree._Element) -> str:
    """The field a manual set is based on, by caption where it leads back.

    Returns:
        The ``level`` of its first member through ``_shown_formula``, unbracketed;
        "" for a set without members.
    """
```

Uses `set_xml._member_elems`, `formula_fields._shown_formula`, `formula_text._unbracket`.

## HOW

- `tableau_list_sets` with `name`: `hits` keeps the `<group>` element with its `SetInfo`
  (already zipped); `_set_details(info, field)` adds `field: <caption>` after the first
  line for a manual set (`info.members is not None`) when `field` is not empty. The
  overview line is unchanged.
- Command: `_set_lines` zips `_sets(ds)` with `_read_sets(ds)` (same order); `_set_text`
  writes `manual, field <caption>` (and `manual, field <caption>, also holds ranges`).
- Docstring of `tableau_list_sets`: "… shows every member and the field of a manual set".

## DATA

```
Region Set: manual, 2 members
field: Region
members (2): East, West
```

Command: `- Region Set: manual, field Region`

## TESTS

- `tests/tools/test_field_details.py`: a manual set made with `tableau_add_set` shows
  `field: Region` with `name`; a Top N set shows no `field:` line; the overview unchanged.
- `tests/describe/test_describe_markdown.py`: expected set lines gain `, field <caption>`;
  update every existing expectation with a manual set.
- Regenerate `tests/description_snapshot.json`, tool list under `TOOL_LIST_LIMIT`.
- Slow / integration: `tests/test_tool_snapshot.py`, `tests/test_mcp_client.py`,
  `tests/describe/test_describe_command.py`.
