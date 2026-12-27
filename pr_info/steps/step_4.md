# Step 4: the tool `tableau_create_workbook`

## LLM prompt

Read `pr_info/steps/summary.md`, issue #144 (Expected, Constraints, Tests) and this file.
Implement step 4 only, test first: create the tool module
`src/tableau_local_mcp/tools/workbook_create.py` with the input model and the tool, using the
helpers of `csv_workbook.py` (steps 2 and 3); register the module, add the clause to the
server instructions, and update the guard tests and both tool snapshots. Run the project's
checks, then make one commit.

## WHERE

- `src/tableau_local_mcp/tools/workbook_create.py` (new; module docstring: "MCP tool that
  creates a new workbook from a CSV file."; imports `_read_csv`, `_column_types`,
  `_package_name`, `_build_workbook`, `_package_bytes` from `tableau_local_mcp.csv_workbook`)
- `src/tableau_local_mcp/server.py`: add `workbook_create` to the `tools` import list
- `src/tableau_local_mcp/app.py`: `INSTRUCTIONS`
- `tests/tools/test_workbook_create.py` (new)
- `tests/test_tool_labels.py`, `tests/test_project_dir.py`, `tests/test_mcp_client.py`,
  `tests/test_server.py`, `tests/test_tool_failures.py`, `tests/test_instructions.py`
- `tests/tool_snapshot.json`, `tests/description_snapshot.json` (regenerate with
  `env_vars={"UPDATE_TOOL_SNAPSHOT": "1"}`, review the diff, rerun without it)

## WHAT

```python
class CreateWorkbookInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    filepath: WorkbookPath  # the new .twbx
    csv_path: str = Field(..., min_length=1,
        description="CSV file to copy into the workbook, relative to the project folder")

@mcp.tool(
    name="tableau_create_workbook",
    annotations=tool_labels(read_only=False, destructive=False, idempotent=True,
                            title="Create Workbook from CSV"),
)
async def tableau_create_workbook(params: CreateWorkbookInput) -> str

def _write_new_file(path: str, given: str, data: bytes) -> None
```

- Labels: never replaces a file (not destructive); a repeated call is refused and changes
  nothing (idempotent).
- Docstring, short (the tool list is near `TOOL_LIST_LIMIT`), without `tableau_save_workbook`:
  creates a new `.twbx` from one UTF-8 CSV with one datasource and an empty `Sheet 1`; the file
  is written at once and never replaces an existing file; a column is a date only for
  `YYYY-MM-DD`, a number only for plain numbers such as `1846.50`, else text.
- `_write_new_file`: `open(path, "xb")`; `FileExistsError` → the "exists" refusal; any other
  `OSError` → delete the file if this call created it, then `ToolFailure` naming `given` and
  `e.strerror`.
- `INSTRUCTIONS` in `app.py`: after "Edits stay in memory until tableau_save_workbook writes
  them." add "tableau_create_workbook writes its new file at once."

## ALGORITHM

```
target = _check_path(params.filepath, (".twbx",)); source = _check_path(params.csv_path, (".csv",))
if os.path.exists(target): raise ToolFailure(f"'{params.filepath}' exists already: nothing was written. Choose a new name.")
if not os.path.isfile(source): raise ToolFailure(f"File not found: {params.csv_path}")
data = Path(source).read_bytes()
separator, header, rows = _read_csv(params.csv_path, data); types, unrecognised = _column_types(header, rows)
name = _package_name(source)
tree = _build_workbook(Path(source).stem, name, header, types, separator)
_write_new_file(target, params.filepath, _package_bytes(f"{Path(target).stem}.twb", workbook_bytes(tree, b""), f"Data/{name}", data))
```

The CSV file is read once; the same `data` bytes go to `_read_csv` and into the package, so
the copy equals what was checked.

## DATA

The reply: a `_reply` line, then the field list.

```
Created 'sales.twbx' from 'sales.csv': datasource 'sales', sheet 'Sheet 1'. The CSV was copied into the workbook; later changes to it don't reach it. Kept as text, number or date format not recognised: Price.
sales: 4 fields
dimensions, date (1): Order Date
dimensions, string (2): Region, Product
measures, real (1): Amount
```

The field list comes from `_datasource_fields(ds)` and `_field_labels` of the built tree,
grouped as `f"{role}s, {datatype}"` in datasource order, through `_fit_groups(groups, head=…,
hint="")`. The "Kept as text" sentence is left out when no column is named.

## TESTS

`tests/tools/test_workbook_create.py`:

- end to end: create `sales.twbx` from a CSV; `check_workbook` is empty; the packed CSV equals
  the original byte for byte; then `tableau_create_worksheet` (Amount by Region),
  `tableau_add_calculated_field`, `tableau_create_dashboard`, `tableau_save_workbook`;
  `check_workbook` again empty; `tableau_read_workbook_structure` and `tableau_list_fields` on
  the saved file
- the reply: fields with type and role, the copy sentence, the unrecognised column named
  (decimal commas), not named when all columns are recognised
- semicolon CSV, empty cells, postcodes `01234` stay text with their zeros
- refused: an existing target (bytes unchanged afterwards), a missing CSV, a Latin-1 CSV,
  empty and duplicate header names, a target and a CSV path outside the project folder, a
  `.twb` target, a CSV path that isn't `.csv`; after each refusal no target file exists
- a write error leaves no partial file: monkeypatch `open` in the tool module so that it
  creates the target file for real, then returns a file object whose `write()` raises
  `OSError`; the call fails with a `ToolFailure` naming the target, and afterwards the target
  file no longer exists

Guard tests:

- `tests/test_tool_labels.py`: `tableau_create_workbook` joins `tableau_save_workbook` as a
  writing tool without `_store_workbook(`
- `tests/test_project_dir.py`: `EXTRA_ARGS["tableau_create_workbook"] = {"csv_path":
  "missing.csv"}`; in `test_all_tools_with_a_filepath_check_the_file_type` the new tool expects
  `a workbook` / `.twbx`
- `tests/test_mcp_client.py`: `EXPECTED_TOOL_COUNT = 82`; if `test_tool_list_size_budget` fails,
  first shorten the docstring and field description, then raise `TOOL_LIST_LIMIT` to the
  measured size plus 5%
- `tests/test_server.py`: `EXPECTED_TOOL_COUNT = 82`; both count checks use it, the one
  without the query tool (82) and the one with it (`EXPECTED_TOOL_COUNT + 1`, 83)
- `tests/test_tool_failures.py`: a `CLIENT_CASES` row for the new module,
  `("workbook_create", "tableau_create_workbook", {"filepath": "new.twbx", "csv_path":
  "missing.csv"}, "File not found")`; its `filepath` overrides the fixture's `.twb`, so
  `test_every_tool_module_has_a_client_case` and `test_failure_reaches_client_as_error` pass
- `tests/test_instructions.py`: add `tableau_create_workbook` to the tool names that
  `test_instructions_are_sent` asserts, so the new `INSTRUCTIONS` clause is tested;
  `test_no_description_mentions_saving` passes unchanged

Slow or integration tests: none.
