# Summary: Split 7 — fields, groups, bins, filters and sorts; finish (#29)

Move the last 22 tools (with their 20 input models) out of `src/tableau_local_mcp/server.py` into seven new
tool modules under `src/tableau_local_mcp/tools/`. Then `server.py` keeps only `main()` and the
tool-module registration import. Code moves unchanged. Shared rules: epic #9.

## Architectural / design changes

- **Before:** `server.py` (2,309 lines) holds 22 tools, their models, a long module docstring,
  legacy checker header lines and `main()`. It is on `.large-files-allowlist`.
- **After:** every tool lives in `tools/<topic>.py`, one module per topic, each under 600 lines.
  `server.py` is a ~45-line entry point: one-line docstring, `from tableau_local_mcp.app import mcp`,
  the registration import of all 27 tool modules, and `main()`. No header lines, no allowlist entry.
- Tools register on the `FastMCP` instance when their module is imported; `server.py` imports
  them all. The import direction stays `server` → `tools` → core modules. Tool modules never
  import `server` or each other. Nothing is re-exported from `server.py`.
- Behaviour is unchanged: 80 tools, same schemas (tool snapshot unchanged), same test count.
  The save logic stays inside `tableau_save_workbook`.
- `ReadWorkbookInput` and `DatasourceSelector` stay in `models_common.py`. No module-level
  constants or private helpers move.
- `tools/filters.py` (from #25) stays as it is.

## Files

Created (`src/tableau_local_mcp/tools/`):

| Module | Symbols (move order) |
|---|---|
| `workbook.py` | `tableau_read_workbook_structure`, `tableau_list_fields`, `ModifyConnectionInput`, `tableau_modify_connection`, `SaveWorkbookInput`, `tableau_save_workbook`, `SetDatasourceCaptionInput`, `tableau_set_datasource_caption` |
| `field_properties.py` | `HideFieldInput`, `tableau_hide_field`, `SetFieldDescriptionInput`, `tableau_set_field_description`, `SetDefaultAggregationInput`, `tableau_set_default_aggregation`, `ConvertFieldRoleInput`, `tableau_convert_field_role`, `SetGeoRoleInput`, `tableau_set_geo_role` |
| `field_organization.py` | `AddAliasInput`, `tableau_add_alias`, `OrganizeFoldersInput`, `tableau_organize_folders`, `AddTableCalculationInput`, `tableau_add_table_calculation` |
| `groups_bins.py` | `AddGroupInput`, `tableau_add_group`, `AddBinInput`, `tableau_add_bin` |
| `filters_worksheet.py` | `AddWorksheetFilterInput`, `tableau_add_worksheet_filter`, `RemoveWorksheetFilterInput`, `tableau_remove_worksheet_filter`, `AddRelativeDateFilterInput`, `tableau_add_relative_date_filter` |
| `filters_datasource.py` | `AddDatasourceFilterInput`, `tableau_add_datasource_filter`, `RemoveDatasourceFilterInput`, `tableau_remove_datasource_filter` |
| `sorts.py` | `AddSortInput`, `tableau_add_sort`, `RemoveSortInput`, `tableau_remove_sort` |

Modified:

- `src/tableau_local_mcp/server.py`: symbols leave; registration block restored each step; header
  codes and banners removed; in step 7 the file is overwritten with the final content.
- `tests/test_server.py`, `tests/test_round_trips.py` (step 1 only).
- `.large-files-allowlist`, `README.md`, `docs/architecture/architecture.md`, `.claude/CLAUDE.md`
  (step 7 only).

Unchanged: `pyproject.toml`, CI workflow, `tests/tool_snapshot.json`, `__main__.py`.

## Shared procedure for every step (one step = one commit)

1. `mcp__mcp-tools-py__move_symbol(source_file="src/tableau_local_mcp/server.py",
   symbol_names=[...in the listed order...], dest_file="src/tableau_local_mcp/tools/<module>.py",
   dry_run=True)`. Check that the moved class and function bodies are byte-identical. If the tool
   would change moved code, move that piece by hand instead. Check `git status` afterwards: a dry
   run can leave the destination file behind (delete it before the real run).
2. Run the same `move_symbol` call without `dry_run`.
3. Hand edits:
   - Restore the registration block in `server.py` (the move deletes it): paste the template below,
     keeping only the topics that exist after this step.
   - Put the step's header lines at the top of the new module, then its one-line docstring
     (format as in `src/tableau_local_mcp/tools/sets.py`).
   - Remove the step's stale codes from `server.py`'s header and the step's banners
     (a banner is the `# ===` / `# ---` line block, including its rule lines).
4. Run the formatter (it sorts the imports `move_symbol` wrote and wraps long lines).
5. Required checks from the issue:
   - `run_ruff_check(select=["F401"], extra_args=["--ignore-noqa"], target_directories=["src"])`:
     findings only in `server.py` and only for registration names. A finding in `tools/` is a stray
     import: delete that import line (never suppress it).
   - `run_pytest_check(extra_args=["tests/test_tool_snapshot.py"])` on its own, then the full run.
   - Test count: in every step, run the full suite before the move (procedure item 1) and note
     its passed count. After the move, the full run's passed count must be identical. This
     matters most in step 1, which changes `tests/test_server.py` and `tests/test_round_trips.py`.
   - File-size check with `max_lines=600`.
   - Plus the project's standard checks. All pass before the commit.
6. Review with the compact diff (`mcp__mcp-workspace__git` `diff`): moved lines unchanged.
7. Commit with `git_commit(paths=[...])`, listing the files of this step.

If after the hand edits the snapshot test alone fails or the tool count is not 80, write one line
to `pr_info/.blocked.txt` and stop.

### Registration block template (final form)

```python
from tableau_local_mcp.tools import (  # noqa: F401
    actions,
    analysis_visuals,
    annotations,
    calc_fields,
    custom_sql,
    dashboard_layout,
    dashboards,
    encodings,
    field_dependencies,
    field_organization,
    field_properties,
    filters,
    filters_datasource,
    filters_worksheet,
    formatting,
    groups_bins,
    hyper,
    parameters,
    sets,
    sorts,
    themes,
    tooltips,
    workbook,
    worksheets_combo,
    worksheets_create,
    worksheets_manage,
    worksheets_modify,
)
```

Topics added per step: 1 `workbook`, 2 `field_properties`, 3 `field_organization`,
4 `groups_bins`, 5 `filters_worksheet`, 6 `filters_datasource`, 7 `sorts`.

## Steps

1. `step_1.md`: `workbook` (+ test updates)
2. `step_2.md`: `field_properties`
3. `step_3.md`: `field_organization`
4. `step_4.md`: `groups_bins`
5. `step_5.md`: `filters_worksheet`
6. `step_6.md`: `filters_datasource`
7. `step_7.md`: `sorts` and finish (final `server.py`, allowlist, docs)

## Tests

Pure move: no new tests. The guards are the existing suite, the tool snapshot run on its own
(the full run misses an unregistered module, because test files import tool modules directly),
and the 80-tool count in `tests/test_server.py`. The project has no slow or integration test
groups. Only step 1 changes test files.
