# Step 1 — `tableau_reorder_shelves` resolves every field or fails

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_1.md`) only.
Write the tests first and confirm they fail, then implement until they pass and the project's checks
are clean. Produce exactly one commit.

## WHERE

- `src/tableau_local_mcp/xml_helpers.py`: new `_build_shelf`
- `src/tableau_local_mcp/tools/worksheets_create.py`: drop the nested `_build_shelf`, use the shared one
- `src/tableau_local_mcp/tools/worksheets_modify.py`: `tableau_reorder_shelves`, `ReorderShelvesInput.cols` description
- `tests/conftest.py`: `sheet_workbook` fixture
- `tests/test_schemas.py`: use `sheet_workbook`
- `tests/tools/test_worksheets_modify.py` (new)

## WHAT

```python
# xml_helpers.py
def _build_shelf(refs: list[str]) -> str:
    """Join qualified refs as Tableau nests them on a shelf: a, or (a / b / …); "" for no refs."""
```

`_build_shelf([])` must return `""`, never `"()"`, so that `_build_shelf(refs) or None` (ALGORITHM)
clears the shelf instead of writing `()`.

```python
# conftest.py
@pytest.fixture
def sheet_workbook(tmp_path: Path) -> Callable[..., Path]:
    """Factory: write a 26.x workbook and add worksheet "Sheet 1" with the given rows and cols."""
    def _make(rows: list[str], cols: list[str], version: str = "26.3") -> Path: ...
    return _make
```

## HOW

- Move the workbook text `TWB` from `tests/test_schemas.py` into `conftest.py` (e.g. `SCHEMA_TWB`).
  `_make` writes it to `tmp_path / "sales.twb"`, calls `tableau_create_worksheet` via `asyncio.run`
  with `worksheet_name="Sheet 1"`, asserts `"Created worksheet" in reply`, returns the path.
- `tests/test_schemas.py::workbook_with_sheet` keeps its version parametrization and calls
  `sheet_workbook(["Amount"], ["Region"], request.param)`.
- `worksheets_create.py`: `rows_el.text = _build_shelf([resolved[f]["qualified_ref"] for f in params.rows if f in resolved]) if params.rows else None` (same for cols). Behaviour unchanged.
- `worksheets_modify.py`: import `_build_shelf`, `_resolve_field_full`; remove the import of
  `_find_column_in_ds` if no longer used.
- `cols` description: replace `['YEAR(Order Date)', 'SUM(Sales)']` with forms that resolve, e.g.
  `['yr:Order Date:ok', 'Sales']`.

## ALGORITHM (`tableau_reorder_shelves`)

```
find ws, table, (ds, ds_name)               # as now
for shelf in (rows, cols) given:
    for f in shelf:
        if f.startswith("["): ref = f                       # already qualified, as now
        else: info = _resolve_field_full(f, ds, ds_name)
              if info is None: return f"Error: Field '{f}' not found in datasource."
              ref = info["qualified_ref"]
# only now change the tree
for each given shelf: find/create <rows>/<cols>; elem.text = _build_shelf(refs) or None
```

## DATA

- Reply unchanged on success. Error text: `Error: Field 'X' not found in datasource.`
- Shelf text: `[federated.sales].[none:Region:nk]`, or `([…].[none:Region:nk] / […].[sum:Amount:qk])`.

## TESTS

`tests/tools/test_worksheets_modify.py` (use `sheet_workbook`, read the cached tree from `state._workbook_cache`):

- plain name `Region` on rows → `<rows>` text is `[federated.sales].[none:Region:nk]`
- unknown field → reply `Error: Field 'X' not found in datasource.`, rows and cols text unchanged
  (also when the unknown field is on `cols` and `rows` is valid)
- two fields on one shelf → `([federated.sales].[none:Region:nk] / [federated.sales].[sum:Amount:qk])`
- `rows=[]` → success, `<rows>` text is `None` (no `()` written), `<cols>` unchanged

Compare text only; the schema can't see this bug. `tests/test_schemas.py` keeps passing.
Slow/integration tests: none.
