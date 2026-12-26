# Step 2: Shared set helpers, and the fixes of `tableau_add_set` and `tableau_list_sets`

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_2.md` only.
> Write the tests first, then add the shared helpers to `tools/sets.py` and use them in
> `tableau_add_set` and `tableau_list_sets`. Don't add the new tool yet. Run the project's
> checks and make one commit.

## WHERE

- `src/tableau_local_mcp/tools/sets.py`
- `tests/tools/test_sets.py`

## WHAT

New helpers in `sets.py`:

```python
_USER = "{http://www.tableausoftware.com/xml/user}"

def _sets(ds: etree._Element) -> list[etree._Element]: ...
def _set_form(group: etree._Element) -> str: ...      # "members"|"single"|"mixed"|"top"|"other"
def _member_elems(group: etree._Element) -> list[etree._Element]: ...
def _member_value(raw: str) -> str: ...
def _member_datatype(ds: etree._Element, level: str, keys: list[str]) -> str: ...
def _write_member(parent: etree._Element, level: str, value: str, datatype: str) -> etree._Element: ...
def _ranking_expression(col: etree._Element) -> str: ...
def _names(items: list[str]) -> str: ...
def _listed(names: list[str]) -> str: ...
```

Every helper is used in this step: `_member_elems` by `tableau_list_sets`, `_listed` by
`_check_unused_inputs`. `_find_set` is not part of this step; step 3 adds it, where
`tableau_modify_set` first uses it.

## HOW

- `_check_unused_inputs` builds its "a, b and c" text with `_listed`.
- `_ranking_expression` replaces the inline "calculated alone, else `SUM(…)`" code of
  `tableau_add_set`.
- `_value_key` and `_bare_key` are imported from `tableau_local_mcp.value_keys`.
- `_resolve_field_full` is imported from `tableau_local_mcp.xml_helpers`.

## ALGORITHM

```
_sets: [g for g in ds.findall("group") if g.get(_USER+"ui-builder") == "filter-group"]
_set_form: gf = group.find("groupfilter"); none → "other"
  gf member → "single"
  gf union: kids = gf children; levels = {k.get("level") for k in kids}
            no kids → "other"
            len(levels) != 1 → "other"
            all kids member → "members"
            all kids member or range, at least one member → "mixed"
            anything else → "other"
  gf end with child order and units == "records" → "top"
  anything else → "other"
_member_value: _bare_key(raw.strip()).strip().replace('\\"', '"')
_member_datatype: info = _resolve_field_full(level, ds, ds.get("name", ""))
  info → column_elem datatype (default "string"); else keys[0] starts with '"' → "string",
  with '#' → "date", other → "real"; no keys → "string"
```

- `_set_form` forms:
  - "members": a non-empty union whose children are all `member` on one level.
  - "mixed": a union of `member` and `range` children, at least one `member`, all on one
    level.
  - An empty union, a union on several levels, and every other form are "other".
  - So `_member_elems` is never empty for "single", "members" and "mixed", and
    `_member_datatype` and step 3 can read `_member_elems(group)[0]` safely.
- `_member_elems`: `[gf]` for "single". For "members" and "mixed", the `member` children
  of the union. Only called for these three forms.
- `_names(items)`: the first 10 joined by ", ", plus " and N more" when there are more.

`tableau_add_set` changes:

- Name clash: when the clashing group is in `_sets(ds)`, the error reads
  `Error: A set named '<name>' already exists in '<ds>'. To change it, use tableau_modify_set.`
  A clashing group that isn't a set keeps today's message.
- Members: drop duplicates and keep the order (`dict.fromkeys`). The datatype is
  `_member_datatype(ds, level, [])`, and each member goes in through `_write_member`.
- The reply lists the deduplicated members.

`tableau_list_sets` changes:

- It iterates `_sets(ds)`.
- If `_set_form(s)` is "members", "single" or "mixed", it lists the set as a manual set:
  - Type line: `- **Type:** Manual set`
  - Member line: `- **Members (N):** <_names(values)>`, with values
    `[_member_value(m.get("member", "")) for m in _member_elems(s)]`
  - This replaces the separate "(and N more)" line.
- Otherwise the existing branches for end / bucket / other stay as they are.

## DATA

`_set_form` returns one of the five strings above. `_member_datatype` returns a Tableau
datatype string. All replies stay `str`.

## TESTS

`tests/tools/test_sets.py`. Use `BASE_TWB` and handwritten groups inserted into the Sales
datasource:

- `tableau_add_set` writes `member='1'` on an integer field and `member='#2025-01-31#'` on
  `Order Date` (date). Text stays `'"East"'`, so the existing test keeps passing.
  - `BASE_TWB`'s Sales datasource has no integer column, so this test first adds a
    handwritten one to the test workbook, e.g.
    `<column caption='Store' datatype='integer' name='[Store]' role='dimension' type='ordinal' />`.
- `members=["East", "East", "West"]` writes two members.
- A name clash with an existing set names `tableau_modify_set`. A clash with a group that
  isn't a set doesn't.
- `tableau_list_sets`:
  - A one-member set (`<group …><groupfilter function='member' level='[Region]' member='"East"' user:ui-…/></group>`)
    shows `Manual set` and `Members (1): East`.
  - A member `"5\" pipe"` is listed as `5" pipe`, and `'"5" pipe"'` as `5" pipe`.
  - A set with 12 members lists 10 and "and 2 more".
- `_set_form`, parametrized over handwritten groups:
  - union of members on one level → "members"
  - one `member` directly under `<group>` → "single"
  - union of `member` and `range` on one level → "mixed"
  - empty union → "other"
  - union of members on two levels → "other"
  - union of `member` and `range` on two levels → "other"
  - union with an `except` child → "other"
  - `end` with `order` and `units='records'` → "top"; `end` without `order`, or with
    `units='percent'` → "other"
- The workbook stays unchanged after each error, as in the existing tests.

The tool-level refusal of an empty union ("form can't be changed") is tested in step 3,
where `tableau_modify_set` exists.

Slow or integration tests: none.
