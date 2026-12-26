# Step 4: Fields and datasource

## LLM prompt

Read `pr_info/steps/summary.md` (especially "Topic step recipe") and this file. Implement step 4
only: the new replies of the field and datasource tools and of `tableau_save_workbook`. One
commit.

## WHERE

- `src/tableau_local_mcp/tools/field_properties.py`: `tableau_hide_field`,
  `tableau_set_field_description`, `tableau_set_default_aggregation`, `tableau_convert_field_role`,
  `tableau_set_geo_role`
- `src/tableau_local_mcp/tools/field_organization.py`: `tableau_add_alias`,
  `tableau_organize_folders`, `tableau_add_table_calculation`
- `src/tableau_local_mcp/tools/workbook.py`: `tableau_modify_connection`,
  `tableau_set_datasource_caption`, `tableau_save_workbook`
- `tests/schema_cases/reply_cases_fields.py` (new), registered in `test_reply_snapshot.py`
- `tests/schema_cases/test_reply_snapshot.py`: `_normalise` also replaces the backup timestamp
- Tests asserting these replies: `tests/tools/test_field_properties.py`,
  `test_field_organization.py`, `test_workbook.py`, `tests/test_save_workbook.py` and any other
  found by a search for the tool names

## WHAT: target texts

| Tool | Reply | Notes that stay |
|---|---|---|
| `hide_field` | `Hid field 'Region'.` / `Unhid field 'Region'.` | none |
| `set_field_description` | `Set description of 'Region'.` | none |
| `set_default_aggregation` | `Set default aggregation of 'Amount'.` | none |
| `set_geo_role` | `Set geographic role of 'Region'.` (removing it: `Removed geographic role of 'Region'.`) | none |
| `convert_field_role` | `Converted 'Amount': measure → dimension.` | old role |
| `add_alias` | `Updated aliases of 'Region'.` | `No alias to remove: X.` |
| `organize_folders` | `Set folder 'Main'.` | `No longer in this folder: A.` `Moved from folder 'Old': B.` |
| `add_table_calculation` | `Added table calculation 'Running' ([Calculation_Running]).` | internal name, warnings (#97) |
| `modify_connection` | `Modified connection of 'Sales': server 'a' → 'b', dbname (not set) → 'x'.` | old → new per attribute on one line; the user name only as `username changed`; a path cut to its file name (#104), as today |
| `set_datasource_caption` | `Renamed datasource 'A' → 'B', 2 references updated.` | count: `_count(n, "reference") or "no references"` + ` updated` |
| `save_workbook` | `Workbook saved. Backup: sales.twb.20261226_223002.bak` / `Workbook saved.` without a backup | file name of the backup only, without its folder. The "No changes since the workbook was read" reply stays |

The field names in the replies are the names the workbook stores (as today), not a repeat of the
other inputs.

## HOW

- Every reply goes through `_reply` (`from tableau_local_mcp.replies import _count, _reply`).
- `modify_connection` builds `", ".join(changes)` of `attr 'old' → 'new'` items; the
  `_shown_value` allow list stays the only route of connection values into the reply.
- `save_workbook`: `Path(backup_path).name`.
- Probe whether any of these tools returns without storing. Such a path replies `No change: …`.

## ALGORITHM

```
modify_connection:
  for attr, value in given attributes:
      if attr == "username":
          changes.append("username changed")          # the value is never shown
          continue
      raw_old = conn.get(attr)                        # checked before _shown_value
      old = None if raw_old is None else _shown_value(attr, raw_old)
      new = _shown_value(attr, value)                 # path cut to its file name (#104)
      if old == "" or new == "":                      # a path that cuts to nothing
          changes.append(f"{attr} changed")
          continue
      old_text = "(not set)" if old is None else f"'{old}'"
      changes.append(f"{attr} {old_text} → '{new}'")
  return _reply(f"Modified connection of '{ds_caption}': {', '.join(changes)}.")
```

## DATA

`str`. Snapshot normalisation: `\d{8}_\d{6}` → `<time>`. The `.bak` name holds the
timestamp.

## TESTS

- `tests/schema_cases/reply_cases_fields.py`, with `ReplyCase`s for:
  - the old role of `convert_field_role`;
  - the `add_alias` note;
  - both lists of `organize_folders`;
  - the internal name of `add_table_calculation`, with a `then` call that uses it, e.g.
    `tableau_add_encoding` with `[Calculation_…]`;
  - the reference count of `set_datasource_caption`;
  - the user name never shown by `modify_connection`;
  - the backup file name of `save_workbook`, with a setup that changes the workbook.
- Rewrite or delete old assertions as in the recipe.
- Regenerate `tests/reply_snapshot.json`: only these tools' replies change.
- Slow or integration tests: none
