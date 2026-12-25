# Step 1: Add and remove action tools → `tools/actions.py`

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_1.md` exactly. This is a pure move: change nothing inside moved code. Follow the move method in the summary. Finish with exactly one commit.

## WHERE

- `src/tableau_local_mcp/tools/actions.py`: exists from split 3 and receives the symbols
- `src/tableau_local_mcp/server.py`: source

## WHAT

Move these, in this order (`symbol_names` order):

```python
class AddActionInput(BaseModel): ...
async def tableau_add_action(params: AddActionInput) -> str: ...
class RemoveActionInput(BaseModel): ...
async def tableau_remove_action(params: RemoveActionInput) -> str: ...
```

## HOW

- `move_symbol(source_file="src/tableau_local_mcp/server.py", symbol_names=[...above...], dest_file="src/tableau_local_mcp/tools/actions.py")`
  - `dry_run=True` first, then for real.
- The new symbols land below the existing imports, above `ListActionsInput`. Keep that order. The header, docstring and old code of `actions.py` stay.
- `tableau_add_action` uses the module-level `uuid`, so `actions.py` gains `import uuid`.
- Hand edits:
  - `actions.py` header line 2 becomes `# ruff: noqa: D102, UP006, UP035, UP045`. No pylint line.
  - `server.py`: paste back the full registration block, which this move deletes. It is unchanged: `actions` is already in it.
  - `server.py`: delete the module-level `import uuid`. Otherwise step 2's move copies it into `dashboards.py`.
  - `server.py`: remove these banners:
    - the whole `# ===` / `# Tier 2: Safe Write Tools` / `# ===` block
    - `# --- Tool: Add Action ---`
    - `# --- Tool: Remove Action ---`
  - `# --- Tier 4: Phase 2 God Mode Write Tools ---` stays.

## ALGORITHM

```
copy registration block from server.py
move_symbol dry_run -> check bodies identical, git status
move_symbol for real
paste registration block back; delete `import uuid`; remove 3 banners
extend actions.py noqa line; run formatter
run checks from summary; commit
```

## DATA

- No new data structures. Return values are unchanged: each tool returns a Markdown `str`.
- `actions.py` grows from ~140 to ~516 lines.

## TESTS

- No test file changes: no test refers to the moved symbols.
- These existing tests guard the step: `tests/test_tool_snapshot.py`, run on its own; the tool-count tests in `tests/test_server.py` and `tests/test_mcp_client.py`, which expect 80 tools.
- Slow or integration tests: none.

## Blockers

- If the tool snapshot or the tool count changes after the registration block is restored, write one line to `pr_info/.blocked.txt` and stop.
- If the `F401` check (`--ignore-noqa`) shows anything other than registration names, write one line to `pr_info/.blocked.txt` and stop.

## Commit

`refactor(tools): move add and remove action tools to actions`
