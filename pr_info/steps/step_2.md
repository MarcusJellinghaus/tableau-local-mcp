# Step 2: `tableau_organize_folders` keeps hierarchies, moves fields and reports what left

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_2.md`). Implement step 2 only; step 1 (aliases) is done.
> 1. Write the tests below first and see them fail.
> 2. Change `tableau_organize_folders` as described.
> 3. Update its README entry.
> 4. Make all checks pass and commit once.
>
> Don't touch `tableau_add_alias`, the tool annotations or the input models.

## WHERE

- `src/tableau_local_mcp/tools/field_organization.py`: `tableau_organize_folders`.
- `tests/tools/test_field_organization.py`: new folder tests.
- `tests/test_schemas.py`: a new `test_folder_move_is_valid`.
- `README.md`: the `tableau_organize_folders` entry.

## WHAT

```python
async def tableau_organize_folders(params: OrganizeFoldersInput) -> str: ...  # signature unchanged
```

There are no new helpers. `OrganizeFoldersInput` stays unchanged, including the no-effect `role`.

## HOW

- The field lookup, the missing-field error, the creation of `<folders-common>` through `_insert_in_ds_order` and the case-insensitive lookup of the target folder all stay as they are.
- Docstring, free text before `Args:`:

  > Set the fields of a folder in a datasource, creating the folder if needed. The list replaces the folder's fields: fields not given leave the folder, and the reply names them; an empty list clears it. A field given here leaves any other folder it was in, and the reply names that folder. Hierarchies in the folder stay.

  Keep the line about `tableau_save_workbook`.
- README: `tableau_organize_folders`: Set the fields of a folder in a datasource; fields leave their old folder, hierarchies stay.

## ALGORITHM

```
new_names = list(dict.fromkeys(col.get("name", "") for col in cols))       # each field once, in order
display = {c.get("name", ""): c.get("caption") or c.get("name", "").strip("[]") for c in ds.iter("column") if c.get("role")}
left, moved_from = [], {}                                                    # moved_from: folder name -> [display names]
for folder in folders_common.findall("folder"):
    for item in folder.findall("folder-item[@type='field']"):
        name = item.get("name", "")
        if folder is target: folder.remove(item); if name not in new_names: left.append(display.get(name, name.strip("[]")))
        elif name in new_names: folder.remove(item); moved_from.setdefault(folder.get("name", ""), []).append(display.get(name, name.strip("[]")))
append one <folder-item name=… type='field'> to target per new name
```

Find or create the target folder before the loop, so that a new folder takes part too (it has no entries). A `folder-item` of any type other than `field` is never removed. A folder emptied by a move stays.

## DATA

The reply is Markdown that starts with `Successfully organized folder`. It names the folder and the datasource caption. Fields are shown by their display names, and only the lines that aren't empty appear:

```
- **Fields (2):** Net Amount, Size
- **No longer in this folder:** Region
- **Moved from folder 'Calculations':** Size
```

There is one `Moved from` line per old folder. `**Fields (0):**` shows `none`. The reply ends with the line about `tableau_save_workbook`. The reply has no `Role` line, as today.

## TESTS

In `tests/tools/test_field_organization.py`, add a helper `_folder_items(path) -> dict[str, list[tuple[str, str]]]` that maps each folder name to its `(type, name)` entries.

- A second folder call: folder `F` with Amount, then `F` with Region → `F` holds only `[Region]`, and the reply says Amount is no longer in the folder (by its caption `Amount`).
- A field moved between folders: `F` with Amount, then `G` with Amount → `F` has no entry for Amount, `G` has it, `F` still exists, and the reply says `Moved from folder 'F'`.
- A kept hierarchy: the start XML has `F` with a field and a `<folder-item name='[Hier]' type='drillpath' />` → after a call with other fields, the drillpath entry is still in `F`. After a call with an empty `field_names`, `F` holds only the drillpath entry.
- The same field twice (`["Amount", "amount"]`) → one entry, and `Fields (1)`.
- The existing folder tests stay and pass.

In `tests/test_schemas.py`, add `test_folder_move_is_valid`:
1. folder `F` with Region and Amount;
2. folder `G` with Region;
3. check that the schema has no errors, for every version of the `workbook_with_sheet` fixture.

If this test fails on XML that this step didn't write (for example the position of `<folders-common>`), write one line to `pr_info/.blocked.txt` and stop.

Slow or integration tests: none. LLM case FLD-05 covers this step and is run by the user (see the summary).
