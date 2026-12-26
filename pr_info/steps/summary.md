# Summary: `tableau_modify_set` — change an existing set in place (#135)

## Goal

A new tool `tableau_modify_set` changes a set without removing and adding it again:

- Manual set: add, remove or replace members.
- Top N set: change the number, the direction and the field it ranks by.

The set keeps its internal name, caption and position in the file. Sheets, formulas and
actions that use it stay valid. All checks run before the first change.

On the way, `tableau_add_set` and `tableau_list_sets` are fixed and share the same
helpers:

- `tableau_add_set` writes members by the field's datatype (numbers bare, dates as
  `#2025-01-31#`) and writes duplicates once. If the name belongs to an existing set, the
  error names `tableau_modify_set`.
- `tableau_list_sets` recognises Tableau's one-member form as a manual set. It removes only
  the outer quotes, so `5" pipe` stays `5" pipe`, and a name from the list can be given to
  the new tool.

## Design (KISS)

All changes take one path: single `<groupfilter>` children are added or removed, nothing is
rebuilt.

- **`new_members` = add + remove.** Compared with the current members: add = new − old,
  remove = old − new. For the `member` + `range` form, all `range` children go too.
  Members that stay keep their XML.
- **The one-member form becomes a `union` first.** A single `member` directly under
  `<group>` is replaced in place (a `<desc>` may follow) by a
  `<groupfilter function='union'>` that takes over the member's `user:` attributes and
  holds the member. Then the normal add/remove path runs. This only happens when something
  changes.
- **Nothing changed → nothing stored.** "Already in the set" alone, or Top N values equal
  to the current ones, give a success reply "nothing changed". The tree isn't stored.
- **Datatype from one lookup.** `_member_datatype` uses `_resolve_field_full(level)`,
  which also finds fields that exist only in the connection. If no column is found, it
  guesses from the first existing member: `"…"` is text, `#…#` a date, else a number. The
  key is then written with the same `_value_key`.
- **Comparing members.** `_member_value(raw)` removes outer blanks, one outer pair of `"`
  or `#` (`_bare_key`), outer blanks again, and reads `\"` as `"`. Stored members and
  inputs both go through it, and an added member is written from its normalised value.
  The comparison is exact: upper and lower case matter.
- **Forms.** `members` is a non-empty union of `member` children on one level; `mixed` a
  union of `member` and `range` children on one level. An empty union, a union on several
  levels and every other form are `other` and refused.

### Decisions on the two open questions

- **A value with `"` in it** is written as given, without any escape: the escape hasn't
  been checked in Tableau. `\"` is only accepted when comparing.
- **`set_name`** matches the caption or the internal name without brackets, ignoring case,
  as `tableau_remove_set` does. Only sets count (`user:ui-builder='filter-group'`).

## Architectural changes

- A new core module `value_keys.py` gets the key helpers of #109, moved from
  `tools/field_organization.py`:
  - `_alias_key` is renamed `_value_key`, because it now serves alias keys and set members.
  - `_bare_key` keeps its name.
  - The behaviour doesn't change.
  - Not in `xml_helpers.py`: it has 582 lines and would pass the 600-line limit.
  - `value_keys` joins the bottom layer in `.importlinter`, next to `xml_helpers`.
- `tools/sets.py` gets small shared helpers. Tool modules can't import each other, so they
  stay in this module:

  | Helper | Purpose |
  |---|---|
  | `_sets(ds)` | The `filter-group` groups of a datasource |
  | `_find_set(ds, name)` | A set by caption or internal name, ignoring case (step 3) |
  | `_set_form(group)` | `"members"`, `"single"`, `"mixed"`, `"top"` or `"other"` |
  | `_member_elems(group)` | The `member` groupfilters of a manual set |
  | `_member_value(raw)` | A member without quotes, `#` and blanks, for comparing and listing |
  | `_member_datatype(ds, level, keys)` | The datatype used to write members |
  | `_write_member(parent, level, value, datatype)` | One `member` groupfilter |
  | `_ranking_expression(col)` | A calculated field alone, else `SUM(…)` |
  | `_names(items)` | At most 10 names, then "and N more" |
  | `_listed(names)` | `a, b and c` |
- New tool `tableau_modify_set` in `tools/sets.py`, with the labels `destructiveHint=True`
  and `idempotentHint=True`. The tool count goes from 79 to 80.
- `sets.py` stays below 600 lines. The new tests go into a new file.
- **File-size fallback (step 3).** Before the tool code lands, step 3 estimates the final
  size of `sets.py`. If it would pass 600 lines, step 3 first moves the shared set helpers
  (the step 2 helpers and `_find_set`) with `move_symbol` into a new core module
  `src/tableau_local_mcp/set_xml.py`:
  - It imports from `xml_helpers` and `value_keys`, so it joins the layer
    `workbook_io | dashboard_xml | action_xml | worksheet_xml | set_xml` in `.importlinter`,
    not the bottom layer.
  - `docs/architecture/architecture.md` gets one line for it in the module list.
  - `tools/sets.py` imports the helpers from it; `tableau_add_set` and `tableau_list_sets`
    behave as before.

## Files

Modified:

- `src/tableau_local_mcp/tools/field_organization.py`: imports `_value_key` and `_bare_key`
  from `value_keys.py`
- `.importlinter`: `value_keys` in the bottom layer
- `src/tableau_local_mcp/tools/sets.py`: the helpers, the fixes of the two existing tools,
  the new tool
- `tests/tools/test_sets.py`: `tableau_add_set` and `tableau_list_sets` fixes
- `tests/schema_cases/cases_datasource.py`: schema cases `modify_set-*`
- `tests/test_failed_calls.py`: a failing `tableau_modify_set` call
- `tests/test_server.py`, `tests/test_mcp_client.py`: `EXPECTED_TOOL_COUNT`,
  `TOOL_LIST_LIMIT`
- `tests/tool_snapshot.json`: regenerated
- `tests/llm_test_setups.py`, `tests/LLM_TEST_PLAN.md`: case SET-07
- `README.md`, `docs/architecture/architecture.md`: tool counts and tool list;
  `architecture.md` also lists `value_keys.py`

Created:

- `src/tableau_local_mcp/value_keys.py`
- `tests/tools/test_set_modify.py`
- Only with the file-size fallback: `src/tableau_local_mcp/set_xml.py` (plus the
  `.importlinter` and `architecture.md` lines for it)

## Steps

1. Move the key helpers to the new core module `value_keys.py`.
2. Shared set helpers, and the fixes of `tableau_add_set` and `tableau_list_sets`.
3. `tableau_modify_set` for manual sets, with registration and the tool bookkeeping.
4. `tableau_modify_set` for Top N sets.
5. LLM test case SET-07.
