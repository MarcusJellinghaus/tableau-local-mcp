# Step 8: MCP tool `tableau_check_workbook`

Read `pr_info/steps/summary.md` first. Implements decisions 11, 12, 15 (tool side), 17
(no change to `INSTRUCTIONS`).

## LLM prompt

> Implement step 8 of `pr_info/steps/summary.md` as described in `pr_info/steps/step_8.md`:
> add the read-only tool `tableau_check_workbook` in `tools/workbook_check.py`, register
> it, and update counts, snapshots and docs. Tests first. One commit.

## WHERE

- New: `src/tableau_local_mcp/tools/workbook_check.py`.
- `src/tableau_local_mcp/server.py`: add `workbook_check` to the tools import.
- New test: `tests/tools/test_workbook_check_tool.py`.
- Counts 81 → 82: `tests/test_server.py`, `tests/test_mcp_client.py`, `README.md` (badge,
  three sentences, the tool list, the project structure line),
  `docs/architecture/architecture.md`.
- Snapshots: `tests/tool_snapshot.json`, `tests/description_snapshot.json` (regenerate
  with `UPDATE_TOOL_SNAPSHOT=1`, review the diff).
- `docs/architecture/architecture.md`: one bullet for the tool module's cache handling.
- `tests/LLM_TEST_PLAN.md`: line 87 says `check` is now also the MCP tool; add a case
  (e.g. `DMG-06: Is demo.twbx healthy? Setup: a formula names a field that doesn't exist.
  Names the field and the fix, without a save`) and a coverage row for the tool.

## WHAT

```python
@mcp.tool(
    name="tableau_check_workbook",
    annotations=tool_labels(read_only=True, destructive=False, idempotent=True,
                            title="Check Workbook"),
)
async def tableau_check_workbook(params: ReadWorkbookInput) -> str
```
Description: two short sentences, at most ~300 characters, without the word
`tableau_save_workbook`, e.g. "Check a workbook for damage: schema, names, windows,
zones, unknown fields, missing data files. Checks the unsaved edits if there are any,
else the file, and lists problems the edits caused apart from those already in the file."
If `test_tool_list_size_budget` fails, shorten it; don't raise `TOOL_LIST_LIMIT`.

## HOW

- `_check_path` for the path and type (refusal → `ToolFailure`, decision 12).
- Reads `context.workbooks` and `context.disk_state` directly; never `_parse_workbook`,
  `_check_unchanged` or `_store_workbook`, so nothing is cached and no edit is lost.
- Edits exist when the cached tree's `_tree_hash` differs from the stored hash.
- An `OSError` from `read_package` → `ToolFailure(f"Could not read '{given}': {reason}")`.
- A `server-refuses` warning becomes a problem of kind `unreadable` (decision 15).

## ALGORITHM

```
key = _check_path(given); tree = context.workbooks.get(key)
edited = tree is not None and _tree_hash(tree) != context.disk_state[key][1]
if not exists(key) and not edited: raise ToolFailure(f"File not found: {given}")
root, entries, file_found = read_package(Path(key)) if exists(key) else (None, None, [])
disk = promote(file_found) + (check_root(root, entries) if root is not None else [])
if not edited: return report(disk)
memory = [f for f in file_found if f.kind == "package"] + check_root(tree.getroot(), entries)
    # file_found's `package` findings include the "must hold one .twb" finding (step 1),
    # so it is in disk and memory alike and `compare` counts it as old, never as fixed
if _file_stamp(key) != context.disk_state[key][0]: return report(memory, note=NO_COMPARISON)
new, old = compare(disk, memory); return report(old, new)
```
`NO_COMPARISON` = "The file changed or was removed on disk since it was read: no
comparison with it, and a save will be refused."

## DATA

Reply text from `report` (step 7).

## TESTS

`tests/tools/test_workbook_check_tool.py`:
- damaged and prepared workbooks come from the `damage`/`damage_rich` fixtures in
  `tests/conftest.py` and the snippets of `tests/check_samples.py` (step 1);
- the sample and a prepared dashboard (`damage_rich()`, or a dashboard made with
  `tableau_create_dashboard`) → `No problems found`;
- a problem only in memory (an edit that breaks a formula reference) → under
  `From the unsaved edits:`; only on disk and fixed by the edit → not listed; in both →
  under `Already in the file on disk:`;
- the file changed on disk while edits are in memory → memory checked, the note line,
  and the edits are still cached afterwards;
- the file deleted from disk while edits are in memory → no `ToolFailure`, the
  in-memory workbook is checked, the `NO_COMPARISON` note line is shown, and the edits
  are still cached afterwards;
- broken zip, broken XML, a file only the server refuses → a reported problem, not an
  error;
- missing file, `.xlsx`, a path outside the project folder → `ToolFailure`;
- a `.twbx` with two `.twb` entries → the package problem is reported, without edits
  under `Problems:` and, after an edit to the first `.twb`, under
  `Already in the file on disk:` (not dropped as fixed);
- the cached tree is unchanged by the call.
- Updated: tool counts, snapshots; `tests/test_tool_labels.py` and
  `tests/test_instructions.py` need no change and must pass.

Slow or integration tests: `tests/test_mcp_client.py` (tool count and list size).
