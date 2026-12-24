# Step 1 — Start command `tableau-local-mcp`

## LLM prompt

Read `pr_info/steps/summary.md` and this file. Implement step 1 only: first write the scratch probe
and run it (the command case must fail), then make the code change, rerun the probe until both cases
pass, delete the probe, and commit `server.py` and `pyproject.toml` as one commit. Change nothing else in
these files, and don't run `pip install .` in the checkout.

## WHERE

- `server.py` — the last lines only (the `# Main` section; find it with `search_files`, never read the whole file).
- `pyproject.toml` — new `[project.scripts]` table.
- `.scratch/test_probe_issue5_start_command.py` — temporary, deleted before the commit, never committed.

## WHAT

`server.py`, replacing the current `if __name__ == "__main__": mcp.run(transport="stdio")`:

```python
def main() -> None:
    """Run the MCP server over stdio."""
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
```

`pyproject.toml`, placed after `[project.urls]`:

```toml
[project.scripts]
tableau-local-mcp = "server:main"
```

## HOW

- pip reads `[project.scripts]` and creates `tableau-local-mcp` (`tableau-local-mcp.exe` on Windows)
  in the environment's `Scripts`/`bin` folder. That command imports the installed module `server`
  and calls `main()`.
- The existing `# Main` banner comment stays.

## Probe (TDD; test first)

`.scratch/test_probe_issue5_start_command.py`, run with
`run_pytest_check(extra_args=["-p", "no:cacheprovider", ".scratch/test_probe_issue5_start_command.py"], timeout_seconds=900)`.

- Module-scoped fixture, using `tmp_path_factory`:
  - `base/project`: a copy of `pyproject.toml`, `requirements.txt`, `README.md`, `LICENSE` and `server.py`.
  - `base/venv`: a fresh environment made with `sys.executable -m venv`.
  - run `<venv python> -m pip install .` with `base/project` as working folder.
  - return the path of the environment's script folder (`Scripts` on Windows, else `bin`) and the copy's path.
- One test, parametrized over two cases. Each case starts its process by full path, so PATH doesn't matter:
  - command: `<scripts>/tableau-local-mcp(.exe)`, no args, cwd `base`, so the installed module is tested.
  - checkout: `<scripts>/python(.exe) server.py`, cwd `base/project`.
- Assert that the tool count is 80.

ALGORITHM (tool count):

```
params = StdioServerParameters(command=cmd, args=args, cwd=cwd)
async with stdio_client(params) as (read, write):
    async with ClientSession(read, write) as session:
        await session.initialize()
        return len((await session.list_tools()).tools)
# called from the sync test with asyncio.run(...)
```

Expected: before the code change, the command case fails because the command doesn't exist, and the
checkout case passes. After the change, both pass.

Precondition: the environment must be created and `pip install .` must succeed. If it fails for a reason
outside this change (e.g. no network, pytest missing), write one line to `pr_info/.blocked.txt` and stop.

When both cases pass, delete the probe with `delete_this_file`. The temporary folder is cleaned up by pytest.

## DATA

- `main()` returns `None`. It blocks while the stdio server runs.
- The probe compares one `int` tool count to 80.

## TESTS

- Test files to write or change: none in the repository. Only the temporary scratch probe above.
- Slow or integration tests: none in the project. The probe needs network access for `pip install .`.

## Commit

`server.py`, `pyproject.toml` — e.g. "Add tableau-local-mcp start command".
