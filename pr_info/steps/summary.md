# Summary — #103: Tool descriptions ask for an absolute path and mention tools that aren't there

## Goal

Text that clients see changes, behaviour does not:

- Every `filepath` parameter says the path is relative to the project folder:
  - workbook tools, `tableau_save_workbook` included: `Workbook path, relative to the project folder`
  - Hyper tools, `tableau_query_hyper` included: `Path to a .hyper or .twbx file, relative to the project folder`
- A refused path names the path, the reason and the folder once each:
  `Path '<as given>' refused: <reason>. Use a path relative to the project folder '<folder>'.`
- `tableau_describe_hyper_table` no longer mentions SQL.
- `tableau_save_workbook` names its one exception: a file changed or removed on disk is refused and
  the edits are discarded.

## Architectural / design changes

- **Shared annotated path types.** The `filepath` text and `min_length=1` move out of the 77 input
  models into two plain assignments:
  - `WorkbookPath = Annotated[str, Field(description=..., min_length=1)]` in `models_common.py`
  - `HyperPath = Annotated[str, Field(description=..., min_length=1)]` in `tools/hyper.py`

  Each model then reads `filepath: WorkbookPath` (or `HyperPath`). These are plain assignments, not
  `type X = ...`, because the project supports Python 3.11. The types hold no file type check: the
  existing `validate_filepath` validators stay (#102 replaces them). The JSON schema is the same
  apart from the description, so `tests/tool_snapshot.json` (which strips descriptions) stays as it is.
- **Refusal reason chosen when the check fails.** `normalize_path` from `mcp-coder-utils` stays the
  only thing that checks the path. `_check_path` only reads the reason from the failure in its
  `except` branch. The library's message is no longer appended: it repeats the path, and shows an
  expanded home folder or the target of a link loop.

  | Failure | Reason |
  |---|---|
  | `..` among the path's parts | `'..' is not allowed` |
  | `OSError` (link loop, other system errors), or a NUL character | `it can't be resolved` |
  | any other `ValueError` (outside, link leading outside, unknown drive, `~`) | `it lies outside, or a link leads outside` |

  "No project folder is set" stays as it is.
- **Description free text only.** The new save sentence goes in the docstring's free text, not in
  `Returns`/`Raises`, which the compact tool list cuts (#105).
- The size of the tool list grows by about 500 characters (with SQL: about 79,475, limit 80,400),
  so `TOOL_LIST_LIMIT` stays.

## Files to modify

Source (`src/tableau_local_mcp/`):

- `models_common.py`: `WorkbookPath`, module docstring, the two shared models
- `workbook_io.py`: `_check_path`
- `tools/hyper.py`: `HyperPath`, the three Hyper models, docstring of `tableau_describe_hyper_table`
- `tools/workbook.py`: workbook models incl. `SaveWorkbookInput`, docstring of `tableau_save_workbook`
- the other tool modules with a workbook `filepath` field: `actions.py`, `analysis_visuals.py`,
  `annotations.py`, `calc_fields.py`, `custom_sql.py`, `dashboards.py`, `dashboard_layout.py`,
  `dashboard_tree.py`, `encodings.py`, `field_dependencies.py`, `field_organization.py`,
  `field_properties.py`, `filters.py`, `filters_datasource.py`, `filters_worksheet.py`,
  `formatting.py`, `groups_bins.py`, `parameters.py`, `sets.py`, `sorts.py`, `themes.py`,
  `tooltips.py`, `worksheets_combo.py`, `worksheets_create.py`, `worksheets_manage.py`,
  `worksheets_modify.py`

Tests:

- `tests/test_mcp_client.py`: description tests (steps 1–3)
- `tests/test_project_dir.py`: `test_refusals` and `_assert_refused` (step 4)

Docs:

- `README.md`: "Save workflow" (step 3), project tree line of `models_common.py` (step 1)
- `docs/architecture/architecture.md`: line of `models_common.py` (step 1)
- `tests/LLM_TEST_PLAN.md`: case CLEAR-01 (step 1)

No files or folders are created besides `pr_info/steps/`.

## Steps

1. [step_1.md](./step_1.md): shared path types and the `filepath` descriptions
2. [step_2.md](./step_2.md): description of `tableau_describe_hyper_table` without SQL
3. [step_3.md](./step_3.md): description of `tableau_save_workbook` names the exception
4. [step_4.md](./step_4.md): refusal message names path, reason and folder once each

## Out of scope

- `filename` of `tableau_modify_connection`: it is written into the workbook, not opened.
- File type checks of `filepath` (#102), the server instructions (#89), the raised failures (#88).
