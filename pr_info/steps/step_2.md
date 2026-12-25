# Step 2 — `field_properties.py`: use `_find_datasource`

## LLM prompt

> Read `pr_info/steps/summary.md` and this file (`pr_info/steps/step_2.md`). Implement step 2 only:
> add the `write_twb` and `run_tool` fixtures to `tests/conftest.py`, write the tests in
> `tests/tools/test_field_properties.py` first, see them fail, then change
> `src/tableau_local_mcp/tools/field_properties.py`. All checks must pass; finish with one commit.

## WHERE

- `src/tableau_local_mcp/tools/field_properties.py`
- `tests/conftest.py` (fixtures `write_twb`, `run_tool`)
- `tests/tools/test_field_properties.py` (new)

## WHAT

Tools changed (signatures unchanged): `tableau_hide_field`, `tableau_set_field_description`,
`tableau_set_default_aggregation`, `tableau_convert_field_role`, `tableau_set_geo_role`.

## HOW

- Import `_find_datasource` from `tableau_local_mcp.xml_helpers`.
- In each of the five tools, replace the `for ds in root.findall(".//datasource")` loop and the
  `if target_ds is None: return "Error: Datasource not found."` block with
  `target_ds, _ = _find_datasource(tree, params.datasource_name)`.
- The `ValueError` it raises is caught by each tool's existing `except Exception` and returned as
  `Error: ValueError: Multiple datasources found … Available: …`.
- Drop `root = tree.getroot()` where it becomes unused.

## ALGORITHM

```
tree = parse
target_ds, _ = _find_datasource(tree, params.datasource_name)   # raises → "Error: ..."
col = _find_column_in_ds(target_ds, params.field_name)
... unchanged ...
```

## DATA

Replies unchanged on success; several datasources and no name → `Error: ValueError: Multiple datasources found. Please specify datasource_name. Available: A, B`.

## TESTS

`tests/conftest.py` — shared fixtures used by every later test file and `tests/test_schemas.py`
(see summary):

```python
@pytest.fixture
def write_twb(tmp_path: Path) -> Callable[[str], Path]:
    """Write a workbook XML string to tmp_path / "wb.twb" and return the path."""

@pytest.fixture
def run_tool() -> Callable[..., str]:
    """Run an async tool: run_tool(tool, model, **fields) -> asyncio.run(tool(model.model_validate(fields)))."""
```

`tests/tools/test_field_properties.py` (new; uses `write_twb` and `run_tool`):

- Parametrised over the five tools (with valid other inputs, e.g. `hidden=True`, `description="d"`,
  `aggregation="avg"`, `new_role="dimension"`, `geo_role="country"`): workbook with two datasources
  that both have the field, no `datasource_name` → reply starts with `Error` and lists both
  datasources; neither datasource's column changed (fails today: first datasource silently changed).
- `tableau_hide_field` with one datasource and a worksheet that references it → succeeds and sets
  `hidden="true"` on the top-level column, not on anything inside the worksheet.

Slow / integration tests: none.
