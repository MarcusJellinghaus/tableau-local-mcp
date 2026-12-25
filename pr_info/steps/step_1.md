# Step 1: output extension must match the workbook's

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_1.md`) of issue #49:
write the tests below first, check that they fail, then change `tableau_save_workbook` so they pass.
Do only this step; the `.twbx` rebuild is step 2. One commit with tests and implementation.

## WHERE

- `src/tableau_local_mcp/tools/workbook.py`: `SaveWorkbookInput`, `tableau_save_workbook`
- `tests/test_save_workbook.py` (new)

## WHAT

- `SaveWorkbookInput.output_path` description becomes:
  `"Optional output path. If omitted, overwrites the original (after creating a backup). Must have the same extension as filepath."`
- `tableau_save_workbook`: new check right after `filepath` and `output` are computed, before the
  cache lookup. Move the `output = ...` line up for that.
- Branch condition `filepath.endswith(".twbx") and output.endswith(".twbx")` →
  `filepath.endswith(".twbx")`.

## HOW

No new imports or decorators. The check returns text; no pydantic validator (errors are returned as
`Error ...` text, `docs/architecture/architecture.md`).

## ALGORITHM

```
filepath = expanduser(params.filepath)
output = expanduser(params.output_path) if params.output_path else filepath
ext = splitext(filepath)[1]                 # ".twb" or ".twbx", lowercase by the validator
if splitext(output)[1].lower() != ext:
    return f"Error: output_path must end in '{ext}', like the workbook. Nothing was written."
... existing cache lookup, mtime check, backup, write ...
```

## DATA

Error text, exactly: `Error: output_path must end in '.twbx', like the workbook. Nothing was written.`
(`'.twb'` for a `.twb` workbook). `_workbook_cache` and `_workbook_disk_state` stay untouched.

## TESTS

`tests/test_save_workbook.py`, using the `twb_path` / `twbx_path` fixtures from `conftest.py`.
Local helpers (small copies, test modules don't import each other):

- `_add_double(path: Path) -> str` — `tableau_add_calculated_field` with `Double = [Amount] * 2`
- `_save(path: Path, output: Path | None = None, backup: bool = True) -> str`
- `_formulas(xml: bytes) -> list[str | None]`

Tests:

- `test_save_refuses_other_extension` — parametrized over (fixture name, output name, ext):
  `("twb_path", "out.twbx", ".twb")`, `("twbx_path", "out.twb", ".twbx")`, `("twbx_path", "out", ".twbx")`;
  fixture via `request.getfixturevalue`. Edit, save to `tmp_path / output`. Assert the result equals
  the exact error text, the output doesn't exist, no `*.bak` in `tmp_path`, and
  `str(source) in state._workbook_cache`.
- `test_save_refuses_other_extension_keeps_existing_output` — write `b"old"` to
  `tmp_path / "out.twbx"`, edit `twb_path`, save there with backup on (the default). Assert the
  result equals the exact error text (`'.twb'`), `out.twbx` still holds `b"old"`, and no `*.bak` in
  `tmp_path`. Fails before the fix: the old code backs up the existing output first, then
  overwrites it with plain XML.
- `test_twbx_saved_to_upper_case_extension_is_a_zip` — edit `twbx_path`, save to
  `tmp_path / "OUT.TWBX"`; assert the result starts with `Workbook saved` and
  `zipfile.is_zipfile(output)`.

Slow or integration tests: none (no markers are registered).
