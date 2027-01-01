# Step 1: describe_workbook, file list of a .twbx and the cut hint

## LLM prompt

> Read `pr_info/steps/summary.md` and `pr_info/steps/step_1.md`. Implement step 1 only,
> tests first. Follow `.claude/CLAUDE.md`.

## WHERE

- `src/tableau_local_mcp/tools/describe_workbook.py`
- `tests/tools/test_describe_workbook.py`
- `tests/description_snapshot.json` (the docstring change alters it)

## WHAT

- `_package_line(key: str) -> str`: the overview line naming the files in a `.twbx`, or `""`.
- `_FILES_SHOWN = 20`
- In `_overview`, change the hint `"name"` of `_fit_overview` to `"sheet_name"`.

## HOW

- `_overview(root, package: str)` appends `package` to the head lines when it is not empty. The
  head is always shown and not counted when the overview is cut.
- `describe_workbook` passes `_package_line(_check_path(params.file_path))`, after
  `_parse_workbook`.
- Imports: `zipfile`; `context` from `state`; `_check_path`, `_file_stamp`, `_UNREADABLE` from
  `workbook_io`.
- The docstring's overview sentence also names "the files in a .twbx".
- The details with `sheet_name` and the command `describe` get no file line.

## ALGORITHM

```
if not a .twbx, or _file_stamp(key) != context.disk_state[key][0]: return ""
try: infos = [i for i in ZipFile(key).infolist() if not i.is_dir()]   # closed by `with`
except _UNREADABLE: return ""
items = f"{_quoted(name)} ({size:,} bytes)" for the first 20
add "and N more" when there are more than 20
return "Files in the .twbx: " + ", ".join(items)
```

## DATA

One string, e.g. `Files in the .twbx: sales.twb (812 bytes), Image/logo.txt (7 bytes)`.

## TESTS

`tests/tools/test_describe_workbook.py`:

- A `.twbx` shows every file with its size; a `.twb` has no such line.
- 22 files: 20 names and `and 2 more`.
- Unsaved edits in memory and the file removed: the overview still answers, without the line.
  The same for a file changed on disk.
- The two cut-overview tests expect `filter by sheet_name`.
- Existing tests that compare a whole `.twbx` overview get the new line. The size of the `.twb`
  entry differs between sample copies, so compute it in the test or match it by pattern.

Also update `tests/description_snapshot.json`: run `tests/test_tool_snapshot.py` with env var
`UPDATE_TOOL_SNAPSHOT=1`, review the diff, rerun without it.

Slow or integration tests: none.

## Docs

- `README.md`: the `describe_workbook` line names the files in a `.twbx`.
