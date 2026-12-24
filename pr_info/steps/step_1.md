# Step 1: Fixtures and round-trip tests

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_1.md`).
Extend `tests/conftest.py` and create `tests/test_round_trips.py` exactly as described below.
Do not change `server.py`, `tests/test_server.py` or `MINIMAL_TWB`. Tests only, no fixes.
One commit for this step.

## WHERE

- `tests/conftest.py` (modified)
- `tests/test_round_trips.py` (new)

## WHAT

### `tests/conftest.py`

```python
RICH_TWB = MINIMAL_TWB.replace(
    "<worksheets />",
    "<worksheets>\n    <worksheet name='Sheet 1'>\n      <table />\n    </worksheet>\n  </worksheets>",
)

def _write_credit_hyper(path: Path) -> None:
    """Write a .hyper with table "public"."t" whose column "Credit Limit" holds 1 to 50."""

@pytest.fixture
def credit_limit_hyper(tmp_path: Path) -> Path:          # existing; body now calls _write_credit_hyper

@pytest.fixture(scope="session")
def session_credit_hyper(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Built once per session; tests must not modify it, only zip it into their own .twbx."""

@pytest.fixture
def rich_twb_path(tmp_path: Path) -> Path:               # tmp_path / "rich.twb" holding RICH_TWB

@pytest.fixture
def rich_twbx_path(tmp_path: Path, session_credit_hyper: Path) -> Path:
    """tmp_path / "rich.twbx": entry "rich.twb" (RICH_TWB) + "Data/Extracts/rich.hyper"."""
```

`_write_credit_hyper` is the body of today's `credit_limit_hyper` moved into a function (same
`server._get_hyper_process()` + `Connection(..., CreateMode.CREATE)` code, same SQL).

### `tests/test_round_trips.py`

```python
COUNT_SQL = 'SELECT COUNT(*) FROM "public"."t"'
FORMAT_XPATH = ".//column[@name='[Amount]']/format[@attr='format-string'][@value='$#,##0']"

def _save(path: Path, original: bytes) -> None:
    """Save once; assert exactly one .bak next to path, holding `original`."""

CASES = [pytest.param(tool_fn, model_cls, args, xpath, id=...), ...]

@pytest.mark.parametrize("tool, model, args, xpath", CASES)
def test_round_trip(rich_twb_path: Path, tool, model, args, xpath: str) -> None: ...

def test_twbx_round_trip_keeps_hyper_extract(rich_twbx_path: Path, session_credit_hyper: Path) -> None: ...
```

## HOW

- Imports: `asyncio`, `zipfile`, `Path`, `pytest`, `lxml.etree`, `import server`.
- Tool functions are referenced directly in `CASES` (`server.tableau_add_parameter`, ...), called as
  `asyncio.run(tool(model(filepath=str(path), **args)))`.
- Each test uses its own `tmp_path` and saves exactly once (backup names have 1-second resolution).
- Nothing touches the workbook file between the tool call and the save.

## DATA — the case table

| id | tool | model | args | XPath that must match after reload |
|----|------|-------|------|------------------------------------|
| `parameter` | `tableau_add_parameter` | `AddParameterInput` | `param_name="Threshold", datatype="integer", current_value="5"` | `.//datasource[@name='Parameters']/column[@caption='Threshold']` |
| `set` | `tableau_add_set` | `AddSetInput` | `set_name="West Only", field_name="Region", members=["West"]` | `.//datasource[@name='federated.sales']/group[@caption='West Only']` |
| `worksheet` (xfail strict) | `tableau_create_worksheet` | `CreateWorksheetInput` | `worksheet_name="By Region", rows=["Region"], cols=["Amount"]` | `.//worksheet[@name='By Region']` |
| `dashboard` | `tableau_create_dashboard` | `CreateDashboardInput` | `dashboard_name="Overview", worksheets=[{"worksheet_name": "Sheet 1"}]` | `.//dashboard[@name='Overview']//zone[@name='Sheet 1']` |
| `format` | `tableau_format_field` | `FormatFieldInput` | `field_name="Amount", format_string="$#,##0"` | `FORMAT_XPATH` |
| `color` | `tableau_set_color_palette` | `SetColorPaletteInput` | `worksheet_name="Sheet 1", mark_color="#4e79a7"` | `.//worksheet[@name='Sheet 1']/style/style-rule[@element='mark']/format[@attr='mark-color'][@value='#4e79a7']` |

Marker for `worksheet`:

```python
pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="#<N>: tableau_create_worksheet reads params.measure_filter, which CreateWorksheetInput lacks",
)
```

`raises=AssertionError` limits the expected failure to the XPath assertion; any other exception
(wrong kwarg, `ValidationError`, fixture error) still fails the test. `#<N>` is the bug issue
filed in step 0 (see summary). If no issue number was handed over, write one line to
`pr_info/.blocked.txt` and stop.

## ALGORITHM

```
test_round_trip:
    original = path.read_bytes()
    asyncio.run(tool(model(filepath=str(path), **args)))
    _save(path, original)                      # save → exactly one .bak == original
    assert etree.parse(str(path)).find(xpath) is not None   # reload from disk

test_twbx_round_trip_keeps_hyper_extract:
    original, hyper = rich_twbx_path.read_bytes(), session_credit_hyper.read_bytes()
    tableau_format_field(Amount, "$#,##0") on the .twbx; _save(rich_twbx_path, original)
    open the zip: entry "Data/Extracts/rich.hyper" == hyper; parse entry "rich.twb", FORMAT_XPATH matches
    assert "| 50 |" in tableau_query_hyper(rich_twbx_path, COUNT_SQL)
```

`_save`: call `server.tableau_save_workbook(server.SaveWorkbookInput(filepath=str(path)))`, then
`assert [b.read_bytes() for b in path.parent.glob("*.bak")] == [original]`.

## TESTS

- Write: `tests/test_round_trips.py` (7 cases: 6 parametrized incl. 1 strict xfail, 1 `.twbx`).
- Slow / integration tests: none (the Hyper process runs locally and is part of the normal suite).
- Expected result: the full suite passes; the `worksheet` case reports as xfailed; the existing
  `tests/test_server.py` tests still pass.
- If any case other than `worksheet` fails, or `worksheet` passes (XPASS), write one line to
  `pr_info/.blocked.txt` naming the case and the tool's reply, and stop.
