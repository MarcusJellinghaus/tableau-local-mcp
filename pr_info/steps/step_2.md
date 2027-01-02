# Step 2: modules and their test files

## LLM prompt

> Read `pr_info/steps/summary.md` and `pr_info/steps/step_2.md`, and implement step 2.
> Renaming only: no change in behaviour.

## WHERE

The module and test file tables in the summary; `.importlinter`;
`docs/architecture/architecture.md`.

## Order

1. `move_file` for the 7 modules and 12 test files.
2. Run the script probe over every `.py` file in `src/` and `tests/` (but not `.scratch/`).
3. Strings, by hand:
   - `tests/test_tool_failures.py`, `CLIENT_CASES`: `"hyper"`, `"dashboard_tree"`,
     `"filters_datasource"`, `"encodings"`, `"themes"`.
   - `tests/test_project_dir.py`: **both** `module_name == "hyper"` → `"extracts"`. One of
     them would keep passing with the old string while testing the wrong file type.
   - `.importlinter`: `datasource_info` → `data_source_info`.
   - The docstring of `test_describe_extract_table_values.py` that names `test_hyper.py`.
4. `docs/architecture/architecture.md`: the module names.
5. Run the formatter (imports re-sort).
6. Search `src/`, `tests/`, `docs/`, `pyproject.toml`, `vulture_whitelist.py` for the old
   module names; fix what still means a module. Delete the probe.

## WHAT

The probe: `rename()` from the summary plus

```python
DOTTED = {
    "tableau_local_mcp.tools.themes": "tableau_local_mcp.tools.workbook_format",
    ...  # all 7 rows of the module table
}
MODULES = {"themes": "workbook_format", "encodings": "mark_properties", "hyper": "extracts",
           "filters_datasource": "filters_data_source", "dashboard_tree": "dashboard_layout"}
```

## ALGORITHM

```
for each file:
    names = {}
    for each ast ImportFrom of "tableau_local_mcp.tools", for each alias in MODULES:
        if alias.asname is None: names[old] = new        # only importers: `hyper` is also a local
        else: re.sub(rf"\b{old} as {alias.asname}\b", f"{new} as {alias.asname}")
    if the file aliases `hyper_tools`: names["hyper_tools"] = "extract_tools"
    source = rename(source, names)
    replace every DOTTED key (regex, followed by \b) by its value
```

Collect the aliases with `ast` before editing the source.

## DATA

`names: dict[str, str]` per file, built from that file's imports.

## TESTS

No new tests: the renamed test files and the existing suite cover the renames.
Check that the number of collected tests equals the number before the step.
`tests/reply_snapshot.json`, `tool_snapshot.json` and `description_snapshot.json` are
unchanged. Slow/integration tests for this step: none.
