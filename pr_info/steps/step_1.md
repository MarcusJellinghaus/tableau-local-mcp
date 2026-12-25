# Step 1 — Before/after probe and clean-up of `workbook.py`

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_1.md` exactly.
> First write the scratch probe and record the baseline, **before** touching any source file.
> Then clean up `src/tableau_local_mcp/tools/workbook.py`. Produce exactly one commit, containing only `workbook.py`.

## Precondition

- None of the seven modules listed in the summary has been changed yet: `git diff origin/main...HEAD -- src/tableau_local_mcp/tools/workbook.py src/tableau_local_mcp/tools/field_properties.py src/tableau_local_mcp/tools/field_organization.py src/tableau_local_mcp/tools/groups_bins.py src/tableau_local_mcp/tools/filters_worksheet.py src/tableau_local_mcp/tools/filters_datasource.py src/tableau_local_mcp/tools/sorts.py` is empty.
  If it isn't, write one line to `pr_info/.blocked.txt` and stop.

## Part A — probe (scratch only, not committed)

**WHERE:** `.scratch/test_probe_36.py`. Its working files go in `.scratch/probe_36_work/`, which the probe recreates on every run.

**WHAT:**

```python
def build_dump() -> dict[str, Any]          # {"tools": {...}, "behaviour": {...}}
def flatten(node: Any, path: str = "") -> dict[str, Any]   # "a/b/c" -> leaf value
def test_probe_36(monkeypatch: pytest.MonkeyPatch) -> None
```

**HOW:**

- `import tableau_local_mcp.server` registers all tools; take them from `tableau_local_mcp.app.mcp`.
- Call each tool directly: `asyncio.run(tool(Model(**args)))`, importing the tool and its model from its module.
- Fix the time: `monkeypatch.setattr(workbook_module, "datetime", FixedDatetime)`, where `FixedDatetime.now()` returns `datetime(2026, 1, 1, 12, 0, 0)`.
- Before each case, clear `state._workbook_cache` and `state._workbook_disk_state` in place, and write that case's input files fresh into `.scratch/probe_36_work/<case_id>/`. The absolute paths are then the same on every run.

**ALGORITHM:**

```
dump = {"tools": {t.name: t.model_dump(mode="json") for t in list_tools()},
        "behaviour": {case_id: run_case(case) for case in CASES}}
if probe_36_before.json missing: write it; return
write probe_36_after.json; diff = paths where flatten(before) != flatten(after), as [path, old, new]
write probe_36_diff.json; assert no diff path starts with "behaviour/"
assert every diff path is in ALLOWED (13 entries, see below)
```

**DATA:**

- `run_case` returns `{"output": str, "xml": str | None, "files": {...} | None}`:
  - `xml` is `etree.tostring` of the cached tree after the call, or `None` if nothing was cached.
  - `files` is filled for save cases only. It maps each file name in the case directory (sorted) to:
    - `.twb`: its text;
    - `.twbx`: a list of entries `{filename, sha256 of contents, compress_type, external_attr, date_time}`. `date_time` is left out for the `.twb` entry, which is written from a temp file;
    - other files: their sha256;
    - every file: `mode` = `stat.S_IMODE(os.stat(p).st_mode)`.
- `ALLOWED` holds:
  - for each of the 12 models in the summary table: the path `tools/<tool>/inputSchema/$defs/<Model>/description`;
  - `tools/tableau_add_worksheet_filter/description`.

  Check the real schema layout in `before.json` and adjust the path form if needed. The set must stay these 13 texts.

**Fixtures:** three inline XML strings.

- **A**: two datasources with the same number of columns (`Region` dimension, `Sales` measure, `Order Date` date), plus `Parameters`. Four worksheets:
  - `Sheet1`: `<table><view>` with a `datasource-dependencies` on the first datasource, existing filters and sorts;
  - `Two`: dependencies on both datasources;
  - one with no `name` attribute;
  - `NoTable`, which has no `<table>`;
  - `NoView`, which has a `<table>` but no `<view>`.
- **B**: one datasource.
- **C**: no datasources, and one worksheet `Lonely` (`<table><view>`, no `datasource-dependencies`).

`.twbx` inputs zip a fixture `.twb` together with `Data/extract.hyper` (fixed bytes and a fixed `date_time`). One existing `.twbx` output holds different extra content.

**Cases (all 22 tools):**

- Read and modify: `tableau_read_workbook_structure` (A, B, C), `tableau_list_fields` (B; A with `datasource_name`), `tableau_modify_connection` (set some attributes; no attributes), `tableau_set_datasource_caption` (found, not found).
- Field properties: the 5 field-property tools, each with a found field, a missing field, and an invalid value where the tool checks one.
- Field organisation: `tableau_add_alias` and `tableau_add_group`, with keys that have surrounding spaces; `tableau_organize_folders` (new and existing folder); `tableau_add_table_calculation` (with and without addressing, duplicate).
- `tableau_add_bin`: integer and fractional sizes, duplicate.
- Worksheet filters:
  - `tableau_add_worksheet_filter`: categorical include with 1, 2 and 7 values; exclude with 1 and 7 values; `all`; quantitative range, min and max; unknown worksheet, `NoTable`, `NoView`; datasource count 0, 1 and 2 (with and without `datasource_name`);
  - `tableau_remove_worksheet_filter`: by field, all, none matching;
  - `tableau_add_relative_date_filter`: lastn, current, todate; sheet `Two`; `NoTable`; `NoView`; C's `Lonely` (no datasources: `_find_ws_datasource` raises `ValueError`).
- Datasource filters: `tableau_add_datasource_filter` (include, exclude, range, none given); `tableau_remove_datasource_filter` (by field, all, none matching).
- Sorts:
  - `tableau_add_sort`: natural, field, manual; sheet `Two`; `NoTable`; `NoView`; bad direction; C's `Lonely` (no datasources);
  - `tableau_remove_sort`: by field, all, none matching.
- Save: `tableau_save_workbook` for `.twb` and `.twbx`, each with and without backup, overwrite, new output path and existing output path; nothing cached. First populate the cache with `tableau_set_datasource_caption`.

**Run:** `run_pytest_check(extra_args=["-p", "no:cacheprovider", ".scratch/test_probe_36.py"], env_vars={"PYTHONHASHSEED": "0"})`.

1. Run it once → `probe_36_before.json` is written.
2. Run it again, unchanged → it must pass with an empty diff. This proves the probe is deterministic.
3. Delete `probe_36_after.json`, keep `before.json`.

## Part B — `workbook.py`

**WHERE:** `src/tableau_local_mcp/tools/workbook.py`

**WHAT / HOW:**

- Delete the three header lines.
- Imports: drop `from typing import Optional`; add `from mcp.types import ToolAnnotations`.
- `Optional[str]` → `str | None` (7×).
- The 4 tool decorators get `annotations=ToolAnnotations(title=..., readOnlyHint=..., destructiveHint=..., idempotentHint=..., openWorldHint=...)` with the same values.
- `tableau_read_workbook_structure`: delete the line `inline = ds.get("inline", "")`.
- Both `validate_filepath` methods get this docstring, copied from `calc_fields.py`:
  ```
  """Check that the path names a .twb or .twbx file.

  Returns:
      The unchanged path.

  Raises:
      ValueError: If the path has another extension.
  """
  ```
- `SetDatasourceCaptionInput` docstring: `"""Input for changing a datasource's display name."""`
- `tableau_set_datasource_caption` docstring:
  ```
  """Rename a datasource's display name.

  Returns:
      Markdown confirmation, or a one-line error message.
  """
  ```
- The two `mktemp` lines get these exact trailing comments:
  - `tmp_twb = tempfile.mktemp(suffix=".twb")  # noqa: S306  # a private temp file would change the archive entry's permissions`
  - `tmp_twbx = tempfile.mktemp(suffix=".twbx")  # noqa: S306  # a private temp file would change the saved workbook's permissions`
- Fix any other finding the checks report, without changing behaviour. Leave the other docstrings unchanged.

## TESTS

- Test files written or changed: none in `tests/` (the test count stays unchanged). Scratch probe: `.scratch/test_probe_36.py`.
- Slow or integration tests: none.
- Checks: the project's checks, with pylint run explicitly and mypy with `lxml-stubs` (issue requirements). Then the probe: no `behaviour` diff, and the `tools` diff empty or within `ALLOWED`. Then `run_pytest_check` on the full suite, then `tests/test_tool_snapshot.py` on its own: both green. Then the formatter, then commit `workbook.py` only.
- If `lxml-stubs` is not installed, write one line to `pr_info/.blocked.txt` and stop.

Commit message: `refactor(tools): type and lint clean-up of workbook.py`
