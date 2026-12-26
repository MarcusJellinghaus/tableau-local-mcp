# Step 3: remove the copied `filepath` validators; `WorkbookPath` strips the path

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_3.md`) of issue
#102 test first: write the tests below, see them fail, then change the code until they and the
whole suite pass. One commit for the step.

## WHERE

- `src/tableau_local_mcp/models_common.py`
- `src/tableau_local_mcp/tools/`: `actions.py` (3), `analysis_visuals.py` (1),
  `calc_fields.py` (2), `custom_sql.py` (1), `field_dependencies.py` (1),
  `field_organization.py` (2), `filters.py` (1), `filters_datasource.py` (1), `formatting.py` (1),
  `groups_bins.py` (2), `hyper.py` (3), `parameters.py` (3), `sets.py` (3), `tooltips.py` (2),
  `workbook.py` (2), `worksheets_create.py` (1), `worksheets_manage.py` (1)
- Tests: `tests/test_project_dir.py`, `tests/tools/test_workbook.py`, `tests/tools/test_hyper.py`,
  `tests/test_models_common.py` (new), `tests/test_mcp_client.py`

## WHAT

```python
# models_common.py
WorkbookPath = Annotated[
    str,
    StringConstraints(strip_whitespace=True),
    Field(description="Workbook path, relative to the project folder", min_length=1),
]
```

## HOW

- Delete every `@field_validator("filepath")` method `validate_filepath` (32: 2 in
  `models_common.py`, 27 in the workbook tool modules, 3 in `tools/hyper.py`). Validators of
  other fields stay.
- Remove `field_validator` from a module's pydantic import where it becomes unused.
- `RenameWorksheetInput` keeps `ConfigDict(extra="forbid")` without `str_strip_whitespace`;
  move the docstring note into a comment there: sheet names keep their outer spaces,
  `WorkbookPath` strips the path.
- `HyperPath` stays as it is: the Hyper input models strip all strings.
- Precondition: `tests/test_tool_snapshot.py` must still pass with the `StringConstraints`
  change. If the listed schemas change, write one line to `pr_info/.blocked.txt` and stop.

## ALGORITHM

None: deletions, plus one annotation.

## DATA

Input models are unchanged apart from the removed validators; `filepath` arrives stripped in
every workbook tool.

## TESTS

- `tests/test_project_dir.py`: new `test_no_input_model_validates_filepath`: for every model of
  `_filepath_tools()`, no entry of `model.__pydantic_decorators__.field_validators` lists
  `filepath` in its `info.fields`.
- Through `model_validate`, each in the test module of the tool it calls:
  - `tests/tools/test_workbook.py`: edit and save under the upper-case spelling: copy
    `tests/sample_workbooks/basic/demo.twbx` to `tmp_path / "UPPER.TWBX"` and keep a copy as
    the original; add a calculated field (`tableau_add_calculated_field`, formula
    `[Amount] * 2`); `tableau_save_workbook` with `filepath="UPPER.TWBX"` replies
    `Workbook saved`; `check_workbook(path, original)` from `tests/workbook_check.py` returns `[]`
  - `tests/tools/test_hyper.py`: a Hyper tool accepts `.HYPER`: copy `session_credit_hyper` to `tmp_path / "CREDIT.HYPER"`;
    `tableau_list_hyper_tables(HyperFileInput.model_validate({"filepath": "CREDIT.HYPER"}))`
    lists table `t`
  - `tests/test_models_common.py` (new, mirrors `models_common.py`): a model without
    `str_strip_whitespace` strips the path through `WorkbookPath`:
    `SetDatasourceCaptionInput.model_validate({"filepath": " a.twb ", ...}).filepath == "a.twb"`
- `tests/test_mcp_client.py`: `test_validation_error_reaches_client` sends `{"filepath": ""}`.
- Must keep passing: `test_rename_strips_the_filepath`, `tests/test_tool_snapshot.py`.
- Exercised by: the whole `tests/tools/` folder, `tests/test_mcp_client.py`,
  `tests/test_project_dir.py`. Slow or integration groups: none.
