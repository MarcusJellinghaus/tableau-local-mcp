# Step 3: schema findings with a position-free place, severity from `source-build`

Read `pr_info/steps/summary.md` first. Implements decision 5 and the schema part of
decision 9.

## LLM prompt

> Implement step 3 of `pr_info/steps/summary.md` as described in `pr_info/steps/step_3.md`:
> schema findings name their owner and element path without positions or line numbers,
> and become warnings when `source-build` names a release outside 2026.1–2026.3.
> Tests first. One commit.

## WHERE

- `src/tableau_local_mcp/checks/structure.py`: `schema_findings`, `_schema_severity`,
  `_owner`.
- New test: `tests/checks/test_check_severity.py`.

## WHAT

```python
_PACKAGED_RELEASES = frozenset({"2026.1", "2026.2", "2026.3"})

def _schema_severity(root: etree._Element) -> Severity: ...
def _owner(element: etree._Element) -> str: ...   # nearest top-level worksheet, dashboard
                                                   # or datasource, else "workbook"
def schema_findings(root: etree._Element) -> list[Finding]: ...
```

## HOW

- Validate as today, against the newest XSD (`_schema()` cached).
- For each entry of `schema.error_log`: the element is `root.xpath(error.path)` (first
  hit; none → owner `workbook`). Message is `f"{path without [n]}: {error.message}"`.
  Before relying on `error.path`, check it with a scratch probe.
- No line number in the finding: the same text for a file and for a tree changed in
  memory.

## ALGORITHM

```
match = re.match(r"(\d+)\.(\d+)", root.get("source-build") or "")
if match is None: return "problem"
release = f"{int(match[1])}.{int(match[2])}"
return "problem" if release in _PACKAGED_RELEASES else "warning"
```

## DATA

`Finding(severity, "schema", owner, "/workbook/worksheets/worksheet/table/view: Element 'x': …")`.

## TESTS

`tests/checks/test_check_severity.py`:
- `source-build='2026.2.0 (20262.…)'` with schema damage → problem;
- `source-build='2025.3.0 (…)'` → warning; `source-build='0.0.0 (0000.0.0.0)'` → warning;
- no `source-build`, and `source-build='unknown'` → problem;
- non-schema findings keep `problem` under an old release;
- the place: damage in `Sheet 1` gives owner `worksheet 'Sheet 1'` and a path without
  `[n]`; the same damage after a second worksheet is inserted before it gives the same
  `key`.

The fixtures' `source-build` values (read from the files):
- `tests/sample_workbooks/basic/demo.twbx`: `2026.3.3 (20263.26.1214.1327)` → release
  2026.3, packaged: its schema findings stay **problems**. So the schema cases in
  `tests/checks/test_checks.py`, the `damage`/`damage_rich` fixtures and the tool tests
  of step 1 (`check_file(path) == []`) are unchanged by this step.
- `0.0.0 (0000.0.0.0)`: `SCHEMA_TWB` (`tests/conftest.py`), `BASE_TWB`
  (`tests/schema_cases/schema_case.py`), `tests/compact_workbook.py`,
  `tests/sheet_name_clash.py`, `tests/two_datasources.py` → release 0.0, outside the
  packaged ones: their schema findings become **warnings**. None of them is run through
  the checker today; a test that does so later asserts `check_file(path) == []`
  (warnings included), so schema damage still fails it.
- `test_other_xml_is_a_problem_not_an_exception` in `tests/checks/test_checks.py`
  (`<html>`, no `source-build`) keeps a schema **problem**.

Slow or integration tests: none.
