# Step 3: Dashboard layout tools → `tools/dashboard_layout.py`

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_3.md` exactly. Steps 1 and 2 are done. This is a pure move: change nothing inside moved code. Follow the move method in the summary. Finish with exactly one commit.

## WHERE

- `src/tableau_local_mcp/tools/dashboard_layout.py`: **new**
- `src/tableau_local_mcp/server.py`: source

## WHAT

Move these, in this order (`symbol_names` order):

```python
class AddDashboardObjectInput(BaseModel): ...
async def tableau_add_dashboard_object(params: AddDashboardObjectInput) -> str: ...
class AddDashboardFilterInput(BaseModel): ...
async def tableau_add_dashboard_filter(params: AddDashboardFilterInput) -> str: ...
class AddDashboardContainerInput(BaseModel): ...
async def tableau_add_dashboard_container(params: AddDashboardContainerInput) -> str: ...
class SetDashboardLayoutInput(BaseModel): ...
async def tableau_set_dashboard_layout(params: SetDashboardLayoutInput) -> str: ...
class SetDashboardDeviceInput(BaseModel): ...   # name kept: the snapshot uses it
async def tableau_set_dashboard_size(params: SetDashboardDeviceInput) -> str: ...
class BuildLayoutTreeInput(BaseModel): ...
async def tableau_build_layout_tree(params: BuildLayoutTreeInput) -> str: ...
```

## HOW

- `move_symbol(source_file="src/tableau_local_mcp/server.py", symbol_names=[...above...], dest_file="src/tableau_local_mcp/tools/dashboard_layout.py")`
  - `dry_run=True` first, then for real.
  - The dry run can leave `dashboard_layout.py` behind: check `git status`.
- Hand edits:
  - Top of `dashboard_layout.py`, in the format of `tools/sets.py`:
    ```python
    # mypy: ignore-errors
    # ruff: noqa: ANN001, ANN202, D101, D103, DOC201, F541, UP045
    # pylint: disable=f-string-without-interpolation
    """MCP tools that place, size and arrange zones on dashboards."""
    ```
  - `server.py`: this move leaves only `from tableau_local_mcp.tools import dashboards`. Replace that line with the full block plus `dashboard_layout`, matching the final block in issue #28 (20 names, `dashboard_layout` before `dashboards`).
  - `server.py` header: remove `ANN001` and `ANN202` from the first `# ruff: noqa` line. No other code changes.
  - `server.py`: remove these banners:
    - `# --- Tool: Build Layout Tree ---` (one line)
    - each of the following as the whole three-line `# ===` / `# Tool #NN: ...` / `# ===` block:
      - `# Tool #47: Add Dashboard Object (text, image, blank, web, filter)`
      - `# Tool #63: Set Dashboard Layout (position/size zones)`
      - `# Tool #64: Add Quick Filter to Dashboard`
      - `# Tool #72: Add Layout Container to Dashboard`
      - `# Tool #73: Set Dashboard Device Layout`
  - `# --- Tier 4: Phase 2 God Mode Write Tools ---` stays, directly above `# --- Tool #35: Add Worksheet Filter ---`.

## ALGORITHM

```
copy registration block from server.py
move_symbol dry_run -> check bodies identical, git status
move_symbol for real
add header + docstring; replace leftover import line with full block + `dashboard_layout`
drop ANN001, ANN202 from server.py header; remove 6 banners; run formatter
run checks from summary; commit
```

## DATA

- No new data structures. Return values are unchanged: each tool returns a Markdown `str`.
- `dashboard_layout.py` is ~560 lines including the header, close to the 600 limit.

## TESTS

- No test file changes: no test refers to the moved symbols.
- These existing tests guard the step: `tests/test_tool_snapshot.py`, run on its own; the tool-count tests (80 tools).
- Slow or integration tests: none.

## Blockers

- If `dashboard_layout.py` exceeds 600 lines after formatting, write one line to `pr_info/.blocked.txt` and stop.
- If the tool snapshot or the tool count changes after the registration block is restored, write one line to `pr_info/.blocked.txt` and stop.

## Commit

`refactor(tools): move dashboard layout tools to dashboard_layout`
