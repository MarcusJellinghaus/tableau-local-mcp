# Step 2: modifying tools work on a copy and commit on success

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_2.md`) only. Write
the tests first and check that the rollback cases fail against the current code. Then add the
loader, switch all modifying tools to it, and update the architecture doc. One commit.

## WHERE

- `src/tableau_local_mcp/workbook_io.py`: new function.
- The 22 tool modules listed in the summary: loader swap and import change.
- `tests/test_failed_calls.py`: add the rollback and guard tests.
- `docs/architecture/architecture.md`: "Data flow".

## WHAT

```python
def _parse_workbook_for_edit(filepath: str) -> etree._ElementTree:
    """Return a deep copy of the cached workbook, for a tool that changes it.

    The caller stores the copy with `_workbook_cache[path] = tree` only on success, so a call
    that fails or changes nothing leaves the cached workbook as it was.
    """
    return copy.deepcopy(_parse_workbook(filepath))
```

## HOW

- `workbook_io.py`: `import copy`; add the function directly below `_parse_workbook`.
- Precondition, checked with a scratch probe before switching the tools: the deep copy of a parsed
  `MINIMAL_TWB` gives the same `etree.tostring` bytes and the same `_tree_hash` as the original, and
  `tree.write(..., xml_declaration=True, encoding="utf-8", pretty_print=True)` writes the same bytes
  for both. If not, write one line to `pr_info/.blocked.txt` and stop.
- In every tool function that contains `_workbook_cache[os.path.expanduser(params.filepath)] = tree`
  (63 tools, some with two such lines), replace `tree = _parse_workbook(params.filepath)` with
  `tree = _parse_workbook_for_edit(params.filepath)`.
- Adjust the `from tableau_local_mcp.workbook_io import ...` line in each module: add
  `_parse_workbook_for_edit`; drop `_parse_workbook` where no read-only tool in the module still
  uses it.
- Read-only tools (no `_workbook_cache[` line) stay on `_parse_workbook`.
- For each switched tool, check that the store line is the last statement before its `return` and
  that nothing after it can fail. Change only what breaks this rule.
- `docs/architecture/architecture.md`, "Data flow", replace the bullet
  "Modifying tools change the tree in memory only." with:
  "Modifying tools change a deep copy of the cached tree and store it in `_workbook_cache` only on
  success, so a call that fails or changes nothing leaves the cached workbook as it was. Nothing is
  written to disk."

## ALGORITHM

Tool body after the change:

```
tree = _parse_workbook_for_edit(params.filepath)   # copy of the cached tree
... resolve, edit `tree`, may return an error or raise ...
_workbook_cache[os.path.expanduser(params.filepath)] = tree   # commit, last
return success_reply
```

Guard test:

```
for each module in tableau_local_mcp.tools, for each coroutine function in it:
    src = inspect.getsource(fn)
    if "_workbook_cache[" in src: count it; assert "_parse_workbook(" not in src
assert count >= 63
```

## DATA

`_parse_workbook_for_edit` returns an independent `etree._ElementTree`. Edits to it never touch
`_workbook_cache` until the tool stores it.

## TESTS

`tests/test_failed_calls.py`, added to the file from step 1.

### `test_failed_call_leaves_cache_unchanged`

Parametrised over `CASES`. Each case is a `pytest.param(setup, tool, model, args, expected, id=...)`:
`setup` is a list of `(tool, model, args)` successful calls, run first, that create what the failing
call could damage; `expected` is the exact no-change reply, or `None` for an `"Error"` reply. For each case:

1. Write `RICH_TWB` (from `conftest`) to `tmp_path`, or use `rich_twb_path`.
2. Run the setup calls with `asyncio.run`. Assert each reply does not start with `"Error"`.
3. Call `_parse_workbook(path)` to load the workbook into `state._workbook_cache` (every case; most
   have no setup calls), then `before = etree.tostring(state._workbook_cache[path])`.
4. Run the failing call. Assert the reply equals the case's `expected` text for the three no-change
   cases, and starts with `"Error"` for all others:
   - `theme_no_settings`: `"No theme properties were provided."`
   - `axis_no_changes`: `"No axis changes specified."`
   - `format_no_changes`: `"No format changes specified."`
5. Assert `etree.tostring(state._workbook_cache[path]) == before`.

Every call on this workbook passes `datasource_name="Sales"` where the model has that field, because
`_find_datasource` also counts datasource references inside worksheets (#48).

Cases: one per row of the issue's groups 1 and 2, plus the control-character case. Take argument
names from each tool's input model. Before switching the tools, check that each case fails against
the current code. If a trigger doesn't damage the cache, use another trigger the issue lists for
that tool.

| id | setup | failing call |
|---|---|---|
| `combo_chart` | none | `tableau_create_combo_chart`, a field that can't be resolved |
| `dashboard_object` | `tableau_create_dashboard` with `Sheet 1` | `tableau_add_dashboard_object`, unknown object type |
| `action_url` | dashboard | `tableau_add_action`, type `url` without `url` |
| `layout_tree` | dashboard | `tableau_build_layout_tree`, a child that isn't a dict |
| `filter_mode` | a valid `tableau_add_worksheet_filter` on `Region` | same tool, same field, invalid mode |
| `filter_type` | a valid filter on `Region` | same tool, unknown `filter_type` |
| `sort` | a valid `tableau_add_sort` | same tool, same field, invalid direction |
| `alias` | none | `tableau_add_alias`, wrong value type |
| `group` | none | `tableau_add_group`, wrong value type |
| `modify_worksheet` | `tableau_create_worksheet` with rows `Region`, cols `Amount` | `tableau_modify_worksheet`, new mark type and title, clear rows, unknown field |
| `modify_dashboard` | dashboard | `tableau_modify_dashboard`, new size, unknown `add_worksheet` |
| `set_empty` | none | `tableau_add_set`, no members, no Top N |
| `encoding` | none | `tableau_add_encoding`, invalid type |
| `dashboard_size` | dashboard | `tableau_set_dashboard_size`, invalid value |
| `worksheet_size` | none | `tableau_set_worksheet_size`, invalid value |
| `bin` | none | `tableau_add_bin`, `bin_size=float("inf")` |
| `theme_no_settings` | `tableau_apply_theme` with `background_color` | same tool, no theme settings |
| `axis_no_changes` | none | `tableau_set_axis`, nothing to change |
| `format_no_changes` | none | `tableau_set_worksheet_format`, nothing to change |
| `control_char` | none | `tableau_add_calculated_field`, formula containing `"\b"` |

Add one small fixture or setup entry only where a case needs it; don't add a new workbook string.

### `test_modifying_tools_do_not_use_the_cached_tree`

The guard from ALGORITHM. Collect the modules with `pkgutil.iter_modules` over
`tableau_local_mcp.tools.__path__` and `importlib.import_module`; take functions with
`inspect.getmembers(module, inspect.iscoroutinefunction)`. The count check (at least 63) makes sure the
guard can't pass without finding the tools, without breaking when a tool is added. On failure, name the function.

### Existing tests

Unchanged and must pass, including `tests/test_round_trips.py` (save after a modifying call, now on a
copy) and `tests/test_tool_snapshot.py`.

Slow or integration tests: `tests/test_round_trips.py` (its `.twbx` case uses the Hyper API).
