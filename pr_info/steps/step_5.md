# Step 5: Descriptions snapshot

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_5.md`) only. Write the
test first (it fails: the snapshot file is missing), generate the snapshot, review it, then rerun.
One commit.

## WHERE

- `tests/test_tool_snapshot.py` — shared snapshot helper, new test, docstring
- `tests/description_snapshot.json` — new, generated
- `.large-files-allowlist` — new entry

## WHAT

In `tests/test_tool_snapshot.py`:

```python
DESCRIPTION_SNAPSHOT = Path(__file__).with_name("description_snapshot.json")

def _match_snapshot(path: Path, current: dict[str, Any]) -> None:
    """Compare current with the JSON file; with UPDATE_TOOL_SNAPSHOT=1 write it and fail."""

def _descriptions() -> dict[str, Any]:
    """The instructions, tool descriptions and parameter descriptions clients get."""

def test_descriptions_match_snapshot() -> None: ...
```

`test_tools_match_snapshot` switches to `_match_snapshot(SNAPSHOT, current)`; its behaviour stays.

## HOW

- `_descriptions()` uses `app.mcp.instructions` and `asyncio.run(app.mcp.list_tools())` (the
  compact tool list clients get), with `_parameter_descriptions` from step 4.
- `test_descriptions_match_snapshot` calls `hyper.enable_query_tool()` first, as
  `test_tools_match_snapshot` does.
- Write with `json.dumps(current, indent=2, sort_keys=True) + "\n"`, `encoding="utf-8"`,
  `newline="\n"`, as today; the failure message names the written file.

## ALGORITHM

```
_match_snapshot(path, current):
    if os.environ.get("UPDATE_TOOL_SNAPSHOT") == "1":
        write current to path; pytest.fail(f"Wrote {path.name}: review the diff, then rerun ...")
    assert current == json.loads(path.read_text(encoding="utf-8"))
```

## DATA

```json
{
  "instructions": "Design and improve Tableau dashboards ...",
  "tools": {
    "tableau_add_action": {
      "description": "...",
      "parameters": {"AddActionInput.action_name": "...", "...": "..."}
    }
  }
}
```

About 69,000 chars and 843 lines.

## TESTS

- New `test_descriptions_match_snapshot`.
- Generate: run `tests/test_tool_snapshot.py` with env var `UPDATE_TOOL_SNAPSHOT=1` (fails by
  design after writing both files), rerun without it. `git diff tests/tool_snapshot.json` must be
  empty; if not, write one line to `pr_info/.blocked.txt` and stop. Review
  `tests/description_snapshot.json`: every tool present, `tableau_query_hyper` included, no `null`.
- Module docstring of `tests/test_tool_snapshot.py`: add that the descriptions and the server
  instructions are guarded by `description_snapshot.json`, regenerated with the same variable.

Slow or integration tests: none.

## Allowlist

`.large-files-allowlist`, below the tool snapshot entry:

```
# Descriptions snapshot: generated test data.
tests/description_snapshot.json
```

Then the file-size check must pass.
