# Step 1 — Shared path types and the `filepath` descriptions

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_1.md` of issue #103.
> Write the test first and see it fail, then implement. Keep the change minimal: only the
> `filepath` fields, imports and the docs named below change. One commit for the step.

## WHERE

- `src/tableau_local_mcp/models_common.py`
- `src/tableau_local_mcp/tools/hyper.py`
- every tool module with a workbook `filepath` field (list in the summary), `tools/workbook.py`
  included (`SaveWorkbookInput`)
- `tests/test_mcp_client.py`
- `README.md` (project tree), `docs/architecture/architecture.md`, `tests/LLM_TEST_PLAN.md`

## WHAT

```python
# models_common.py
"""Pydantic input models and path types shared by several tools."""

from typing import Annotated

WorkbookPath = Annotated[
    str,
    Field(description="Workbook path, relative to the project folder", min_length=1),
]

# tools/hyper.py
HyperPath = Annotated[
    str,
    Field(
        description="Path to a .hyper or .twbx file, relative to the project folder",
        min_length=1,
    ),
]
```

## HOW

- Every workbook `filepath: str = Field(..., description="Absolute path to ...", min_length=1)`
  becomes `filepath: WorkbookPath`. That covers the 74 fields in `models_common.py` and the 27 tool
  modules, `SaveWorkbookInput` included. The modules import it with
  `from tableau_local_mcp.models_common import WorkbookPath`.
- `HyperFileInput`, `HyperTableInput` and `HyperQueryInput` use `filepath: HyperPath`. This also
  drops the absolute example path of `HyperFileInput`.
- Every `validate_filepath` validator stays unchanged.
- Remove imports that become unused (e.g. `Field` in a module where `filepath` was its only user).
- Plain assignments only, no `type X = ...` statement (Python 3.11).
- `filename` of `tableau_modify_connection` stays unchanged.
- Docs:
  - `docs/architecture/architecture.md`: `models_common.py: input models and path types shared by several tools`
  - `README.md` project tree: `models_common.py   # Input models and path types shared by several tools`
  - `tests/LLM_TEST_PLAN.md`, CLEAR-01, Check column: `One, with one call and no error. Relative path accepted at once`

## ALGORITHM

None: declarative change.

## DATA

The listed input schema of each tool keeps `type: string` and `minLength: 1` for `filepath`; only
its `description` changes. `tests/tool_snapshot.json` is not regenerated.

## TESTS

`tests/test_mcp_client.py`, new test, using the existing `_list_tools` and `_input_properties`:

```python
WORKBOOK_PATH_TEXT = "Workbook path, relative to the project folder"
HYPER_PATH_TEXT = "Path to a .hyper or .twbx file, relative to the project folder"
HYPER_TOOLS = {"tableau_list_hyper_tables", "tableau_describe_hyper_table", "tableau_query_hyper"}


def test_filepath_descriptions() -> None:
    hyper.enable_query_tool()
    found = {
        tool.name: props["filepath"].get("description")
        for tool in _list_tools().tools
        if "filepath" in (props := _input_properties(tool))
    }
    expected = {
        name: HYPER_PATH_TEXT if name in HYPER_TOOLS else WORKBOOK_PATH_TEXT
        for name in found
    }
    assert found == expected
    assert HYPER_TOOLS <= found.keys()
```

The existing `tests/test_tool_snapshot.py` must pass unchanged.

Slow or integration tests: none.
