# review-implementation review log 1

## Round 1 — 2026-12-26

**Findings**:

src/tableau_local_mcp/tools/sets.py:269 — medium — `tableau_list_sets` shows a "mixed" set (members plus ranges) as "Manual set" with only its members. The ranges disappear from the listing, so the reply misstates what the set holds. A user who then calls `add_members` gets the "holds ranges" refusal without having been shown any range. List the ranges, or mark the set as also holding ranges.
src/tableau_local_mcp/set_xml.py:205 — low — `_change_members`, `_values`, `_line` and `_wrap_in_union` are used only by `tableau_modify_set` and build its reply and error texts. They now sit in the shared core module `set_xml`. The plan's fallback moved only the shared helpers and `_find_set`, and `architecture.md` says a tool module keeps the helpers only it uses. The deviation and its reason (`sets.py` at 598 lines) aren't recorded in `architecture.md`'s `set_xml` line.
src/tableau_local_mcp/tools/sets.py:184 — low — `tableau_add_set` already has the field's column (`field_col`) but gets the datatype again through `_member_datatype(ds, level, [])`. That second lookup goes through `_resolve_field_full`, which matches by caption first, so it can land on a different column than `field_col`. Read `field_col.get("datatype")` directly.
tests/tools/test_sets.py:29 — low — `_with_sales`, `_set_group`, `_union`, `_STORE`, `_SALES_END` and `_RANGE` are copies of `with_sales`, `set_group`, `union_filter` and the constants in `tests/set_samples.py`, which was written for these tests. Import them from there (DRY).

**Decisions**:

tasks

- In src/tableau_local_mcp/tools/sets.py around line 269, make tableau_list_sets show a mixed set (members plus ranges) accurately: list its ranges along with its members, or mark it clearly as also holding ranges, so the listing matches what add_members will refuse. Add a test for listing a mixed set.
- In src/tableau_local_mcp/tools/sets.py around line 184, have tableau_add_set read the datatype from the column it already resolved (field_col.get("datatype")) instead of calling _member_datatype(ds, level, []), which can resolve to a different column because it matches by caption first.
- Record in architecture.md, on the set_xml line, that _change_members, _values, _line and _wrap_in_union live in set_xml even though only tableau_modify_set uses them, and give the reason: sets.py is at its file-size limit (598 lines).
- In tests/tools/test_sets.py, delete the local copies _with_sales, _set_group, _union, _STORE, _SALES_END and _RANGE, and import with_sales, set_group, union_filter and the matching constants from tests/set_samples.py.

**Changes**:

applied
applied
applied
applied
applied

## Round 2 — 2026-12-26

**Findings**:

src/tableau_local_mcp/set_xml.py:270 — low — "Members now" counts every member element. An earlier version of `tableau_add_set` wrote duplicate members twice; on such a set the reply overcounts (`"East"` twice plus West, add South → "Members now: 4" where the set holds 3). Count distinct values (`len(dict.fromkeys(kept)) + len(adds)`).
src/tableau_local_mcp/set_xml.py:104 — low — `_member_datatype` passes the internal level name (e.g. `[Region]`) to `_resolve_field_full`, which tries captions before internal names. If another column has the caption "Region", that column's datatype decides how new members are written: the same hazard round 1 fixed in `tableau_add_set`. Match the level by internal name first (e.g. try `_find_column_in_ds` on the internal name), and fall back to `_resolve_field_full` only for fields stored only in the connection.

**Decisions**:

tasks

- In src/tableau_local_mcp/set_xml.py around line 104, make _member_datatype match the level by its internal name first (for example with _find_column_in_ds on the internal name). Fall back to _resolve_field_full only for fields that exist only in the connection, so a column whose caption matches the level name can't decide the datatype. Add a test where another column's caption equals the level's internal name.
- In src/tableau_local_mcp/set_xml.py around line 270, compute the 'Members now' count from distinct values (e.g. len(dict.fromkeys(kept)) + len(adds)), so a set that already holds duplicate member elements isn't overcounted. Add a test with a duplicated existing member.

**Changes**:

applied
applied
applied

## Round 3 — 2026-12-26

**Findings**:

src/tableau_local_mcp/tools/sets.py:182 — medium — `tableau_add_set` removes duplicates by raw input and writes each member as given, but `tableau_modify_set` cleans its inputs first (strips blanks, outer `"`/`#` and `\"` via `_values`). So `["East", " East"]` gives two members, and `'"East"'` on a text field is written as `""East""`. Both tools are supposed to share how members are written. Using `_values(params.members)` here would make `tableau_add_set` match `tableau_modify_set`.

**Decisions**:

dismiss

**Changes**:

dismiss
