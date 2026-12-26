# Summary: keep earlier aliases and folder content (#109)

## Problem

Both tools in `src/tableau_local_mcp/tools/field_organization.py` replace what is already there and report success:

- `tableau_add_alias` removes the old `<aliases>` before writing, so a second call drops the first call's aliases. It also writes every key in quotes, whatever the field's datatype.
- `tableau_organize_folders` removes every `<folder-item>` of the folder, hierarchies (`type='drillpath'`) included. It leaves a field in its old folder when the field goes into a new one.

## Goal

- `tableau_add_alias` merges: it keeps the existing aliases and their order, sets only the values given, and removes an alias when the alias equals the original value (`North → North`). It writes and compares keys by the field's datatype.
- `tableau_organize_folders` still replaces the folder's list of fields, but:
  - it keeps the folder's hierarchies;
  - it takes the given fields out of every other folder;
  - its reply names the fields that left the folder and the old folder of each moved field.
- Both docstrings (free text, not `Args`/`Returns`) and both README entries say how the tools behave.

## Architectural / design changes

There are no architectural changes:

- no new module and no new import;
- the import rules, `docs/architecture/architecture.md` and the tool annotations stay as they are;
- the input models and therefore `tests/tool_snapshot.json` stay unchanged (#89 owns the annotations).

The design changes are local to `field_organization.py`.

**Aliases: one remove-then-insert path.** For each value given:
1. find every `<alias>` whose key, after removing one pair of `"` or `#`, equals the value;
2. remember the position of the first one and remove all of them;
3. if the alias differs from the value, insert one new `<alias key=… value=…>` at that position, or at the end when there was none.

This one path covers:
- an update;
- duplicate keys (at most one entry remains);
- the order of the other aliases (unchanged);
- wrongly quoted keys from earlier versions (they come back in the datatype's form).

An `<aliases>` left without an `<alias>` is removed.

**Alias keys.** Two small private helpers:
- `_alias_key(value, datatype)`: `string` → `"v"`, `date`/`datetime` → `#v#`, anything else → `v`.
- `_bare_key(key)`: removes one surrounding pair of `"` or `#`.

**Folders: one pass over field entries.** Every `folder-item[@type='field']` in `<folders-common>` is visited once:
- an entry in the target folder is removed; it is reported as "no longer in this folder" unless its field is in the new list;
- an entry of a new field in another folder is removed, and that folder's name is reported.

Then the new field entries are appended, each once. Entries of other types (hierarchies) are never touched. A folder emptied by a move stays.

**Display names in replies.** A map from internal name to caption, else to the name without brackets, is built once per folder call. A stale entry with no column falls back to its name without brackets.

## Decisions settled during planning

| Topic | Decision |
|---|---|
| Wrongly quoted key that gets a new value | Rewritten in the datatype's form (result of the remove-then-insert path) |
| Folder emptied because its field moved | Stays as an empty folder |
| New field entries in a folder with hierarchies | Appended after the existing entries |
| Missing `datatype` on the column | Treated as `string`, as today |

The remaining decisions are in issue #109 ("Decisions" table) and apply unchanged.

## Files

| File | Change |
|---|---|
| `src/tableau_local_mcp/tools/field_organization.py` | Modified: `tableau_add_alias`, `tableau_organize_folders`, docstrings; new private helpers `_alias_key`, `_bare_key` |
| `tests/tools/test_field_organization.py` | Modified: new alias and folder tests |
| `tests/test_schemas.py` | Modified: schema checks after an alias merge, an alias removal and a folder move |
| `README.md` | Modified: the entries for `tableau_add_alias` and `tableau_organize_folders` |

No files are created. If `tests/tools/test_field_organization.py` goes over the line limit, add it to `.large-files-allowlist`; it stays the one test file for the module.

Unchanged and still passing:
- `tests/test_failed_calls.py`: `{"East": 1}` must fail with the workbook unchanged;
- `tests/tool_snapshot.json`.

## Steps

1. `tableau_add_alias` merges, removes and writes keys by datatype (`step_1.md`).
2. `tableau_organize_folders` keeps hierarchies, moves fields and reports what left (`step_2.md`).

The LLM cases FLD-04 (aliases) and FLD-05 (folders) in `tests/LLM_TEST_PLAN.md` already exist and wait for no issue. They start paid Claude sessions through `tests/llm_test_run.py` and are run by the user after the change, not as part of a step.
