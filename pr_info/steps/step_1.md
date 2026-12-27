# Step 1: move the checker into `src/tableau_local_mcp/checks/` with findings

Read `pr_info/steps/summary.md` first. This step changes where the checker lives and what it
returns, not what it finds, with two exceptions listed under DATA.

## LLM prompt

> Implement step 1 of `pr_info/steps/summary.md` as described in `pr_info/steps/step_1.md`:
> move `tests/workbook_check.py` into the new subpackage `src/tableau_local_mcp/checks/`,
> returning `Finding` objects, move its tests to `tests/checks/`, update every import and
> the docs named below, and delete the old files. No new checks yet. One commit.

## WHERE

- New: `src/tableau_local_mcp/checks/__init__.py` (docstring only), `findings.py`,
  `read.py`, `structure.py`, `references.py`, `package.py`, `run.py`.
- New: `tests/check_samples.py`, `tests/checks/test_checks.py`; the `damage`/`damage_rich`
  fixtures go into `tests/conftest.py`.
- Delete: `tests/workbook_check.py`, `tests/test_workbook_check.py`.
- Change imports in: `tests/llm_test_run.py`, `tests/llm_test_setups.py`,
  `tests/test_field_uses_scan.py`, `tests/test_llm_test_run.py`,
  `tests/tools/test_calc_field_formulas.py`, `tests/tools/test_calc_field_modify.py`,
  `tests/tools/test_calc_field_modify_copies.py`, `tests/tools/test_sorts.py`,
  `tests/tools/test_table_calc_formulas.py`, `tests/tools/test_workbook.py`.
- `.importlinter`: last layer becomes `formula_text | checks`.
- Docs: `src/tableau_local_mcp/schemas/README.md` (the schemas are used by `checks/`, not
  only by the tests), `docs/architecture/architecture.md` (same sentence; one bullet for
  `checks/`: "the workbook checker; imports nothing else from the package"; the import
  rules paragraph), `tests/LLM_TEST_PLAN.md` line 39/44 (new names:
  `check_file` and `package_changes` from `tableau_local_mcp.checks`).

## WHAT

`findings.py`
```python
Severity = Literal["problem", "warning"]

@dataclass(frozen=True)
class Finding:
    severity: Severity
    kind: str      # "schema", "name", "window", "thumbnail", "shelf", "filter", "sort",
                   # "encoding", "column-instance", "formula", "zone", "action",
                   # "manifest", "package", "unreadable"
    owner: str     # "worksheet 'Sheet 1'", "dashboard 'Dash'", "action 'Filter'",
                   # "field 'A'", "workbook", "package"
    message: str
    @property
    def key(self) -> tuple[str, str, str]: ...   # (kind, owner, message)
    @property
    def text(self) -> str: ...                   # f"{owner}: {message}"

def problems(findings: Iterable[Finding]) -> list[Finding]: ...  # severity == "problem"
```

`read.py`
```python
SCHEMAS_DIR: Path            # Path(__file__).parents[1] / "schemas"
def read_twb(path: Path) -> bytes
def read_package(path: Path) -> tuple[etree._Element | None, list[str] | None, list[Finding]]
```
`structure.py`: `schema_findings(root)`, `name_findings(root)`, `zone_findings(root, fields)`,
`manifest_findings(root)`.
`references.py`: `fields_by_datasource(root)`, `sheet_findings(root, fields)`,
`formula_findings(root, fields)`, `action_findings(root)`, plus the helpers `_use_problem`,
`_instances`, `_is_built_in` moved unchanged.
`package.py`: `archive_findings(archive: zipfile.ZipFile) -> list[Finding]` (broken entry,
duplicate entries), `package_changes(path: Path, original: Path) -> list[str]` (the
original comparison, decision 16: `[]` unless both are `.twbx`).
`run.py`: `check_root(root) -> list[Finding]`, `check_file(path) -> list[Finding]`.

## HOW

- Move the code of `tests/workbook_check.py` function by function; each `f"{where}: …"`
  string becomes `Finding("problem", kind, owner, message)`. `_sheet_refs` returns
  `(kind, ref)` pairs so a shelf, filter (also `slices/column`), sort and encoding get
  their own kind.
- `read_package` uses the parser of today's checker for now
  (`huge_tree=True, resolve_entities=False`); step 6 changes it.
- `OSError` from opening the file is no longer a finding: it propagates (the command
  turns it into exit code 2, the tool into `ToolFailure`). Damage errors
  (`EOFError`, `ValueError`, `RuntimeError`, `NotImplementedError`, `BadZipFile`,
  `zlib.error`, `XMLSyntaxError`) become one finding of kind `unreadable`, message
  `can't read the file: <reason>`. The reason is `XMLSyntaxError.msg` or `str(error)`,
  never a path.
- `check_root` returns all findings in order, duplicates kept (no `dict.fromkeys`).
- `tests/llm_test_run.check_files` lists every finding, warnings included:
  `[f"{f.severity}: {f.text}" for f in check_file(path)] + (package_changes(path, old) if old.exists() else [])`.
- `package_changes(path, original)` returns `[]` when either archive can't be read
  (`BadZipFile` and the other damage errors): `check_file` already reports the
  unreadable file, so `check_files` gets one `can't read the file:` line, not an
  exception.
- `tests/test_llm_test_run.py` changes beyond imports: the test that writes `b"broken"`
  to `new/demo.twbx` and calls `check_files` asserts the `can't read the file:` message
  instead of `"BadZipFile"` (the reason never names the error type).
- The tool tests that did `check_workbook(path, SAMPLE) == []` (`test_sorts`,
  `test_workbook`, `test_calc_field_formulas`, `test_calc_field_modify`,
  `test_calc_field_modify_copies`, `test_table_calc_formulas`) assert
  `check_file(path) == []` (no finding at all, warnings included) and
  `package_changes(path, SAMPLE) == []`. The sample gives no finding, so a schema
  finding that a later step turns into a warning still fails them.
- `test_llm_test_run.test_prepared_workbook_is_valid` asserts `check_file(path) == []`
  for every case except HYP-08, whose live `demo.csv` is not packed once the extract is
  taken out (a warning from step 5): HYP-08 alone asserts `problems(check_file(path)) == []`.

## ALGORITHM

```
check_file(path):
    root, entries, found = read_package(path)
    return found if root is None else found + check_root(root)
read_package(path):
    if .twbx: open zip → archive_findings
        no .twb → package finding "the package must hold one .twb, found []", root None
        two or more → package finding naming them, then parse the first .twb entry
                      (namelist order, as the server's _twb_entry_name), so its tree is checked
    parse bytes → root; damage error → (None, entries, found + [unreadable])
check_root(root): fields = fields_by_datasource(root); concat all *_findings
```

## DATA

- `list[Finding]`, duplicates kept.
- Behaviour changes, both tested: a missing file raises `FileNotFoundError` (was a
  finding); a message no longer repeats its owner prefix, the owner is a field.

## TESTS

- `tests/check_samples.py` (new helper module, imported directly with
  `from check_samples import …`, like `llm_test_setups`): `SAMPLE`, `DS`, `TABLE`, the
  XML snippets (`ROWS`, `PARAMETERS`, `FILTER`, `ACTIONS`, `DASHBOARD`,
  `DASHBOARD_WINDOW`, …), `Damage` and the `_replace`/`_write` helpers from the old test
  module. Not in a `conftest.py`: `tests/` has no `__init__.py`, so
  `from conftest import …` resolves to `tests/conftest.py`.
- `tests/conftest.py`: the `damage`/`damage_rich` fixtures, built on `check_samples`, so
  `tests/checks/` and `tests/tools/` both see them.
- `tests/checks/test_checks.py`: the old tests adapted to findings (assert on `kind` and
  `message`), plus: a missing file raises `OSError`; equal findings are kept twice;
  a `.twbx` with a second `.twb` gives one `package` finding and nothing else (the
  first `.twb`, the clean sample, is still checked); a `.twbx` without a `.twb` gives
  one `package` finding.
- `package_changes` with a broken new or original archive returns `[]`, no exception.
- Changed test modules listed under WHERE.
- Slow or integration tests: none.
