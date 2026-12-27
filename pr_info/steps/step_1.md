# Step 1: the case test also runs the checker

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_1.md`) only.
Change the test `test_modifying_tool_writes_valid_xml` so it also fails when the call adds a
checker finding, and add the empty `CHECKER_BUGS` dict for expected failures. No production code
changes. Finish with one commit: tests and checks passing.

## WHERE

- `tests/schema_cases/test_schema_cases.py` (modify)
- `docs/architecture/architecture.md` (modify one sentence in "Rules")

## WHAT

```python
from tableau_local_mcp.checks.report import compare
from tableau_local_mcp.checks.run import check_root

# Case id -> the open issue whose bug makes the checker find something after the call.
# The mark applies to this test only. A strict xfail covers the whole test, so it also hides a
# schema or xpath failure of that case: remove the entry as soon as the checker bug is fixed.
CHECKER_BUGS: dict[str, int] = {}


def _param(case: Case) -> Any:  # pytest.param's type is private (ParameterSet)
    """Return the case as a pytest parameter, a strict xfail when it is in CHECKER_BUGS."""


@pytest.mark.parametrize("case", [_param(case) for case in CASES])
def test_modifying_tool_writes_valid_xml(case, tmp_path, schema_errors) -> None: ...
```

## HOW

- `_param` returns `pytest.param(case, id=case.id, marks=marks)`, with
  `marks = [pytest.mark.xfail(strict=True, reason=f"#{CHECKER_BUGS[case.id]}")]` when the id is
  in the dict, else `[]`. The ids stay the same as today (`case.id`); `ids=lambda ...` goes away.
- `_parse_workbook(str(path))` returns the cached `etree._ElementTree`; `check_root` takes the
  root element (`.getroot()`). `check_root` works on a copy, so the cached tree is unchanged.
- Docstring of the test: also "and the checker finds nothing the call added".

## ALGORITHM

```
filepath = start_case(case, path)
tree_before = _parse_workbook(str(path))
before = etree.tostring(tree_before); found_before = check_root(tree_before.getroot())
reply = run_call(...); tree = cached tree
assert XML changed; assert schema_errors(path) == []; xpath check (unchanged)
new, _ = compare(found_before, check_root(tree.getroot()))
assert [f.text for f in new] == [], f"checker found new findings; reply: {reply}"
```

Run the checker assertion last, so a schema failure still shows first. Its own message
(`checker found new findings`) tells a checker failure apart from the schema and xpath ones.

## DATA

- `check_root` -> `list[Finding]`; `compare(before, after)` -> `(new, old)`, both `list[Finding]`.
- The assertion compares the `Finding.text` ("owner: message") of every new finding, all
  severities, so pytest shows them in the diff; the message names the checker and the reply.

## Docs

`docs/architecture/architecture.md`, rule "A changing tool replies through `_reply`": change
"Every new changing tool gets a case in `tests/schema_cases` and a line in the reply snapshot."
to say the case's result must pass the schema and the checker
(`tests/schema_cases/test_schema_cases.py`).

## TESTS

- Changed: `tests/schema_cases/test_schema_cases.py::test_modifying_tool_writes_valid_xml`
  (all cases in `CASES`).
- Slow or integration tests: none.
- Precondition: all cases pass with the checker (measured on `main` 2f262b3). If a case fails
  because the call adds a finding, write one line to `pr_info/.blocked.txt` naming the case id and
  the finding, and stop.
