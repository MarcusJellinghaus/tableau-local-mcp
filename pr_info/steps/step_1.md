# Step 1: Pure move of `server.py`

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_1.md` exactly.
> This step is one commit that contains only the rename of `server.py` to
> `src/tableau_local_mcp/server.py`. Do not change any file content.

## WHERE

- `server.py` → `src/tableau_local_mcp/server.py`

## WHAT

No functions change. The file content is byte-for-byte identical after the move.

## HOW

- Precondition: `server.py` exists at the repo root and `src/tableau_local_mcp/server.py` does not.
  If not, write one line to `pr_info/.blocked.txt` and stop.
- Move with `mcp__mcp-workspace__move_file(source_path="server.py",
  destination_path="src/tableau_local_mcp/server.py")`. It uses `git mv`, so git records a rename.
- Commit only the two paths of the rename (`server.py`, `src/tableau_local_mcp/server.py`).
  No other file in this commit: the issue requires the first commit to be a pure move.

## ALGORITHM

```
check precondition
move_file server.py -> src/tableau_local_mcp/server.py
git status shows a rename only (R server.py -> src/tableau_local_mcp/server.py)
commit with message "refactor: move server.py to src/tableau_local_mcp/"
```

## DATA

None.

## TESTS

- Test files to write or change: none.
- Expected state after this commit: `tests/` cannot import `server` yet, so the test suite fails.
  This is expected and fixed in step 2. Do not fix it in this step: any edit breaks the pure move.
- Slow / integration tests: none.
