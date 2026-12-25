# Step 2: Dashboard lifecycle tools → `tools/dashboards.py`

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_2.md` exactly. Step 1 is done. This is a pure move: change nothing inside moved code. Follow the move method in the summary. Finish with exactly one commit.

## WHERE

- `src/tableau_local_mcp/tools/dashboards.py`: **new**
- `src/tableau_local_mcp/server.py`: source
- `tests/test_round_trips.py`

## WHAT

Move these, in this order (`symbol_names` order):

```python
class DashboardZoneInput(BaseModel): ...
class CreateDashboardInput(BaseModel): ...   # nests DashboardZoneInput
async def tableau_create_dashboard(params: CreateDashboardInput) -> str: ...
class ModifyDashboardInput(BaseModel): ...
async def tableau_modify_dashboard(params: ModifyDashboardInput) -> str: ...
class RenameDashboardInput(BaseModel): ...
async def tableau_rename_dashboard(params: RenameDashboardInput) -> str: ...
class RemoveDashboardInput(BaseModel): ...
async def tableau_remove_dashboard(params: RemoveDashboardInput) -> str: ...
class ListDashboardsInput(BaseModel): ...
async def tableau_list_dashboards(params: ListDashboardsInput) -> str: ...
```

## HOW

- `move_symbol(source_file="src/tableau_local_mcp/server.py", symbol_names=[...above...], dest_file="src/tableau_local_mcp/tools/dashboards.py")`
  - `dry_run=True` first, then for real.
  - The dry run can leave `dashboards.py` behind: check `git status`.
- The local `import uuid` lines inside `tableau_create_dashboard` move unchanged.
- Hand edits:
  - Top of `dashboards.py`, in the format of `tools/sets.py`:
    ```python
    # mypy: ignore-errors
    # ruff: noqa: D101, D103, F541, UP006, UP035, UP045
    # pylint: disable=f-string-without-interpolation
    """MCP tools that create, modify, rename, remove and list dashboards."""
    ```
  - `server.py`: paste back the full registration block, which this move deletes, and add `dashboards` in alphabetical order, after `custom_sql`.
  - `server.py`: remove these banners, each as the whole three-line `# ===` / `# Tool #NN: ...` / `# ===` block:
    - `# Tool #39: Create Dashboard`
    - `# Tool #48: Modify Dashboard (resize, add/remove worksheet zones)`
    - `# Tool #51: Remove Dashboard`
    - `# Tool #52: Rename Dashboard`
    - `# Tool #71: List Dashboards`
- Tests: `move_symbol` rewrites the `dashboard` case in `tests/test_round_trips.py`, and the formatter fixes the overlong line it writes. The result:
  - `dashboards` is in the existing `from tableau_local_mcp.tools import (...)` block, without an alias
  - the case uses `dashboards.tableau_create_dashboard` and `dashboards.CreateDashboardInput`

## ALGORITHM

```
copy registration block from server.py
move_symbol dry_run -> check bodies identical, git status
move_symbol for real
add header + docstring to dashboards.py; paste block back with `dashboards`
remove 5 banners; check test_round_trips import form; run formatter
run checks from summary; commit
```

## DATA

- No new data structures. Return values are unchanged: each tool returns a Markdown `str`.
- `dashboards.py` is ~528 lines including the header.

## TESTS

- `tests/test_round_trips.py`: the `dashboard` case imports from `dashboards`. This is the behaviour test for `tableau_create_dashboard` and must pass.
- These existing tests guard the step: `tests/test_tool_snapshot.py`, run on its own, which catches `dashboards` missing from the registration block; the tool-count tests (80 tools).
- Slow or integration tests: none.

## Blockers

- If the tool snapshot or the tool count changes after the registration block is restored, write one line to `pr_info/.blocked.txt` and stop.
- If `dashboards.py` exceeds 600 lines after formatting, write one line to `pr_info/.blocked.txt` and stop.

## Commit

`refactor(tools): move dashboard lifecycle tools to dashboards`
