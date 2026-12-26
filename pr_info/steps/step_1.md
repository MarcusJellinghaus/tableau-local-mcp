# Step 1: Stop writing `enable-sort-zone-taborder` on new dashboards

Read [summary.md](./summary.md) first.

## LLM prompt

> Implement step 1 of `pr_info/steps/summary.md` as described in `pr_info/steps/step_1.md`, for issue #165. Write the regression test first and run it: it must fail. Then delete the attribute line in `tableau_create_dashboard`, remove the attribute from `BASE_TWB`, and add the Limits bullet to the schema README. Run the project's checks and the full test suite, then make one commit.

## WHERE

- `tests/tools/test_dashboards.py`: new test
- `src/tableau_local_mcp/tools/dashboards.py`: `tableau_create_dashboard`
- `tests/schema_cases/schema_case.py`: `BASE_TWB`
- `src/tableau_local_mcp/schemas/README.md`: section "Limits"

## WHAT

### 1. Test first (`tests/tools/test_dashboards.py`)

```python
def test_create_on_18_1_sample_writes_no_tab_order_attribute(
    tmp_path: Path, run_tool: Callable[..., str]
) -> None:
```

Reuse the module's existing helpers `_create_with_layout(path, layout, run_tool)` and `_root(path)`.

New imports:

- `import shutil`
- `from llm_test_setups import SAMPLE` (as `tests/tools/conftest.py` does)
- add `_parse_workbook` to the existing `from tableau_local_mcp.workbook_io import _check_path`

Don't use the `sample` fixture: it changes the version to 26.3.

### 2. Fix (`dashboards.py`)

In `tableau_create_dashboard`, delete:

```python
    dash.set("enable-sort-zone-taborder", "true")
```

Nothing else changes in the function.

### 3. `BASE_TWB` (`schema_case.py`)

Edit by hand: `<dashboard enable-sort-zone-taborder='true' name='Dash'>` → `<dashboard name='Dash'>`.

### 4. README (`schemas/README.md`)

Add one bullet under "## Limits", next to the "Version" bullet:

```markdown
- **Format 18.1:** the schemas don't show which attributes an 18.1 workbook accepts. An attribute the 26.x schema declares can still make Tableau refuse an 18.1 file, probably when `<document-format-change-manifest>` doesn't list the matching feature.
```

## HOW

- The test runs the tool through the `run_tool` fixture (`tests/conftest.py`), like the other tests in the file.
- The tool does not edit the cached `_parse_workbook` tree in place: it edits a deep copy from `_parse_workbook_for_edit` and then replaces the cached tree with it via `_store_workbook`. After the run, `_root(path)` returns that new tree. So serialize the manifest to bytes **before** running the tool: that snapshot is the "before" state, and comparing bytes works across the two tree objects.

## ALGORITHM (test)

```
path = tmp_path / "demo.twbx"; shutil.copyfile(SAMPLE, path)
manifest = _parse_workbook(str(path)).getroot().find("document-format-change-manifest")
assert manifest is not None; before = etree.tostring(manifest)
assert _create_with_layout(path, "vertical", run_tool).startswith("✅")
db = _root(path).find("./dashboards/dashboard[@name='D']"); assert db is not None
assert db.get("enable-sort-zone-taborder") is None
assert etree.tostring(_root(path).find("document-format-change-manifest")) == before
```

If `demo.twbx` has no `<document-format-change-manifest>` or no worksheet `Sheet 1`, write one line to `pr_info/.blocked.txt` and stop.

## DATA

No new return values or data structures. The tool's reply is unchanged.

## TESTS

- Write: the new test in `tests/tools/test_dashboards.py`. It must fail before the fix, on the attribute assertion.
- Changed test data: `BASE_TWB` in `tests/schema_cases/schema_case.py`. The tests that use it (`tests/schema_cases/`, many `tests/tools/test_*.py`) must still pass.
- `tests/test_tool_snapshot.py` must pass without regenerating `tests/tool_snapshot.json`.
- Slow or integration tests: none.
