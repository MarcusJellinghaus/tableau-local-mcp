# Step 3: `tableau_modify_set` for manual sets

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_3.md` only.
> Write the tests first in `tests/tools/test_set_modify.py`, then add the input model and
> the tool `tableau_modify_set` to `tools/sets.py`, for manual sets only. Top N inputs come
> in step 4. Do the tool bookkeeping listed below in the same commit. Run the project's
> checks and make one commit.

## WHERE

- `src/tableau_local_mcp/tools/sets.py`
- `tests/tools/test_set_modify.py` (new)
- `tests/schema_cases/cases_datasource.py`, `tests/test_failed_calls.py`
- `tests/test_server.py`, `tests/test_mcp_client.py`, `tests/tool_snapshot.json`
- `README.md`, `docs/architecture/architecture.md`

## WHAT

```python
class ModifySetInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: WorkbookPath
    datasource_name: str | None = Field(default=None, description="Datasource name (auto-selected if only one)")
    set_name: str = Field(..., description="Name of the set to change", min_length=1)
    add_members: list[str] | None = Field(default=None, description="Members to add to a manual set")
    remove_members: list[str] | None = Field(default=None, description="Members to remove from a manual set")
    new_members: list[str] | None = Field(default=None, description="Full new member list of a manual set; not with add_members or remove_members")
    # validate_filepath as in the other input models

@mcp.tool(name="tableau_modify_set", annotations=ToolAnnotations(
    title="Modify a Set", readOnlyHint=False, destructiveHint=True,
    idempotentHint=True, openWorldHint=False))
async def tableau_modify_set(params: ModifySetInput) -> str: ...

def _change_members(ds, group, params, set_name) -> list[str] | str: ...
    # reply lines, or an "Error: …" text; changes the tree only when every check passed
```

The docstring (its free text goes to clients, so keep it short) says:

- It changes a set in place; the internal name stays, so sheets and formulas that use the
  set keep working.
- Kind and field can't be changed.
- Members are compared exactly, and aren't checked against the data.
- Call `tableau_save_workbook` afterwards.

## HOW

- Registered by the `@mcp.tool` decorator. `server.py` already imports `sets`.
- `tableau_modify_set` is wrapped in `try/except Exception` like the other tools.
- It edits the tree of `_parse_workbook_for_edit` and calls `_store_workbook` only when
  something changed.

## ALGORITHM

Checks, in this order:

```
given = [n for n in ("add_members", "remove_members", "new_members") if getattr(params, n)]
none given → "Error: No change given. …"
new_members with add/remove, or a value in both add and remove → Error
group = _find_set(ds, set_name); None → "Error: Set '…' not found in '<ds>'. Sets: <_names>"
form = _set_form(group): "other" → Error (form can't be changed); "top" → Error naming
  all given inputs (_listed): they don't apply to a Top N set
form "mixed" and add/remove → Error: only new_members can change this set
```

`_change_members`:

```
old = [_member_value(m.get("member","")) for m in _member_elems(group)]
new_members → add = new − old, remove = old − new (and all range children for "mixed")
missing removes → "Error: '<x>' is not in set '…'. Members: <_names(old)>"
skipped = adds already in old; adds = the rest, deduplicated
no member left and no add → "Error: … the set would be empty"
nothing to add or remove → ["nothing changed", skipped…]  (not stored)
"single" → wrap the member in a union that takes its user: attributes, in place
remove every member/range child that matches; _write_member for each add at the end
```

Notes:

- The level is `_member_elems(group)[0].get("level")`.
- The datatype is `_member_datatype(ds, level, [m.get("member", "") for m in members])`.
- Inputs also go through `_member_value` before they are compared.

## DATA

Reply (lines only when they have content; at most 10 names per line, via `_names`):

```
Changed set 'Core markets' in 'demo':
- Added: South
- Removed: …
- Already in the set: …
- Members now: 3

**Important:** Call `tableau_save_workbook` to persist.
```

Nothing changed:

```
Set 'Core markets' in 'demo': nothing changed.
- Already in the set: South
```

## Bookkeeping in the same commit

- `EXPECTED_TOOL_COUNT = 80` in `tests/test_server.py` and `tests/test_mcp_client.py`.
- `TOOL_LIST_LIMIT` in `tests/test_mcp_client.py`: measure `_tool_list_size` before and
  after the change, then raise the limit by the growth × 1.05, rounded up to 100.
- `tests/tool_snapshot.json`: regenerate with `UPDATE_TOOL_SNAPSHOT=1`, check that the diff
  holds only the new tool, then rerun without the variable.
- `README.md`: 79 → 80 in the badge, the text, the full tool list heading and the source
  tree. Add `` - `tableau_modify_set`: Change the members or Top N settings of an existing set in place. ``
  after `tableau_add_set`.
- `docs/architecture/architecture.md`: "The server has 80 tools".
- `tests/schema_cases/cases_datasource.py`: case `modify_set-add_member`. Setup: an
  `add_set` "S" on Region with `["East"]`. Args `{"set_name": "S", "add_members": ["West"]}`.
  XPath: the union of group "S" holds the member `'"West"'`.
- `tests/test_failed_calls.py`: case `modify_set_missing_member` with the same setup and
  `{"datasource_name": "Sales", "set_name": "S", "remove_members": ["Nope"]}`. Expected
  `None`.

## TESTS

`tests/tools/test_set_modify.py` (new). Handwritten sets in `BASE_TWB`'s Sales datasource;
each error case also asserts that the cached workbook is unchanged.

- Add, remove, both together, `new_members`. Plus:
  - already in the set: the reply says so, the XML has no duplicate
  - add with a duplicate in the input: written once
  - "nothing changed": the tree is not stored
- Errors:
  - not in the set: the error lists up to 10 members
  - removing the last member
  - no change given
  - `new_members` with add, and the same value in add and remove
  - unknown set: the error names the existing sets
  - a hidden action group `[Action (Region)]` without `filter-group`: not found
  - a Top N set given `add_members`: the error names all given inputs
- Forms:
  - "members"
  - "single": becomes a union with the `user:` attributes, stays before `<desc>`
  - "mixed": `new_members` works; add or remove is refused
  - refused: `except`, a condition, a union on two levels
- Text, integer and date members. A member written wrongly by an earlier version
  (`'"1"'` on an integer field, `'" South "'`) matches. A value with `\"` inside matches.
- A field stored only in the connection: the datatype comes from the connection column. No
  column at all: the form of the existing member is copied.
- A set used on Sheet 1 (column-instance and a shelf reference) and in a calculated field's
  formula: after the change, its `name`, `caption`, its index among the datasource's
  children, the XML of the worksheet and the formula are unchanged. Compare the XML with
  `etree.tostring`.

Also run: `tests/test_tool_snapshot.py`, `tests/test_mcp_client.py`,
`tests/test_server.py`, `tests/schema_cases/test_schema_cases.py`,
`tests/test_failed_calls.py`. Slow or integration tests: none beyond these.
