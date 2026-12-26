# Step 2: test harness and first cases

## LLM prompt

Read `pr_info/steps/summary.md` (section "Test design"), then this file. Implement step 2 only:
the harness, the shared tool-scan fixture and the first cases, for tools that already write
valid XML. No production code changes. Make exactly one commit.

## WHERE

- New: `tests/schema_cases/schema_case.py`, `tests/schema_cases/test_schema_cases.py`,
  `tests/schema_cases/cases_worksheets.py`
- Changed: `tests/conftest.py`, `tests/test_failed_calls.py`

## WHAT

`schema_case.py`:

```python
Tool = Callable[[Any], Coroutine[Any, Any, str]]
Call = tuple[Tool, type[BaseModel], dict[str, Any]]

BASE_TWB: str  # static 26.3 workbook, see DATA

@dataclass(frozen=True)
class Case:
    id: str
    tool: Tool
    model: type[BaseModel]
    args: dict[str, Any]
    xpath: str | None = None
    setup: tuple[Call, ...] = ()
    prepare: Callable[[str], str] | None = None
```

`test_schema_cases.py`:

```python
CASES = [*cases_worksheets.CASES]  # later steps add their lists here

def test_base_workbook_is_valid(tmp_path, schema_errors) -> None: ...

@pytest.mark.parametrize("case", CASES, ids=lambda c: c.id)
def test_modifying_tool_writes_valid_xml(case: Case, tmp_path, schema_errors) -> None: ...
```

`tests/conftest.py`:

```python
@pytest.fixture
def modifying_tools() -> dict[str, Callable[..., Any]]:
    """Every coroutine in tableau_local_mcp.tools whose source calls _store_workbook(, by name."""
```

## HOW

- Case files sit next to the test file (no `__init__.py`). Every import of them is
  package-qualified: `from schema_cases import cases_worksheets` and
  `from schema_cases.schema_case import BASE_TWB, Case`. mypy names test modules relative to
  `tests/` (`mypy_path = ["src", "tests"]`, `explicit_package_bases`), and pytest has `tests/`
  on `sys.path` through `tests/conftest.py`, so both resolve these names; bare
  `import cases_worksheets` fails mypy.
- `test_modifying_tools_do_not_use_the_cached_tree` uses the fixture: same assertions
  (`"_parse_workbook(" not in inspect.getsource(fn)`, `len(...) >= 63`).

## ALGORITHM (`test_modifying_tool_writes_valid_xml`)

```
path = tmp_path / "case.twb"; write case.prepare(BASE_TWB) if prepare else BASE_TWB
for tool, model, args in case.setup: reply = run(...); assert not reply.startswith("Error"), reply
tree = _parse_workbook(str(path)); before = etree.tostring(tree)
reply = run(case.tool, case.model, {"filepath": str(path), **case.args})
tree = state.context.workbooks[_check_path(str(path))]
assert not reply.startswith("Error"), reply; assert etree.tostring(tree) != before, reply
assert schema_errors(path) == []; if case.xpath: assert tree.xpath(case.xpath), case.xpath
```

## DATA

`BASE_TWB` (26.3, `xmlns:user`): manifest; datasources `Parameters` (one integer range
parameter "Threshold", `[Parameter 1]`) and `federated.sales` caption `Sales` with Amount
(measure), Region (nominal string), Order Date (ordinal date) and Profit Ratio
(`[Calculation_1]`, measure with `<calculation class='tableau' formula='SUM([Amount])'/>`);
worksheets "Sheet 1" (rows Region, cols Amount, one pane with `<encodings><color>` on Region)
and "Sheet 2" (rows Order Date, cols Amount); dashboard "Dash" with a zone `name='Sheet 1'`;
windows for both sheets and the dashboard. Generate the worksheets once with
`tableau_create_worksheet` and paste the XML, so the base stays static.

First cases in `cases_worksheets.py` (tools that are valid today):

- `tableau_create_worksheet`: rows / cols only; with color, size, label and detail
  (xpath e.g. `//worksheet[@name='New']//encodings/lod`).
- `tableau_rename_worksheet`, `tableau_swap_rows_cols` (xpath on the new name / swapped text).

## TESTS

- The files above. `test_base_workbook_is_valid` parses the base and asserts no schema errors.
- Slow / integration tests: none.
