# Step 2 — README: Installation and Configuration

## LLM prompt

Read `pr_info/steps/summary.md` and this file. Implement step 2 only: edit the Installation and
Configuration sections of `README.md` as described below, then commit `README.md` as one commit. Change
nothing outside these sections, keep the existing clone URL, add no repository URL or fork name, and
don't mention mcp-coder. Step 1 must already be committed: if `pyproject.toml` has no
`[project.scripts]` entry `tableau-local-mcp`, write one line to `pr_info/.blocked.txt` and stop.

## WHERE

`README.md`: `## Installation` (steps 3 and 4) and `## Configuration` → `### Claude Desktop`.

## WHAT

1. **Step 3**: rename the heading `### 3. Install dependencies` to `### 3. Install the server`. The code block
   becomes `pip install .`. Below the block, add one sentence: after updating the checkout, run `pip install .`
   again, because the command runs an installed copy.
2. **Step 4**: the code block runs `tableau-local-mcp` instead of `python server.py`. Keep the comment that
   it waits for input from an MCP client. Below the block, add one line: running from the checkout still
   works with `pip install -r requirements.txt`, then `python server.py`. The two go together, because
   `pip install -r requirements.txt` doesn't create the `tableau-local-mcp` command.
3. **Claude Desktop example**: `"command": "tableau-local-mcp"`, the `args` line removed, `"env": {}` kept.
4. **Tip** (directly below the example, replacing the current venv tip): Claude Desktop doesn't see an
   activated environment, so use the full, absolute path to the command there:
   - macOS/Linux: `/absolute/path/to/tableau-local-mcp/venv/bin/tableau-local-mcp`
   - Windows: `C:\\path\\to\\tableau-local-mcp\\venv\\Scripts\\tableau-local-mcp.exe` (backslashes doubled because it is JSON)

   Keep the tip's existing `> **Tip**:` blockquote style with a `json` snippet showing the `"command"` line.

## HOW

Plain Markdown edits with `edit_file`. No other section changes. "Project Structure" and "How It Works"
still name `server.py`, which is correct.

## ALGORITHM

None.

## DATA

None.

## TESTS

- Test files to write or change: none (documentation only).
- Slow or integration tests: none. The commands documented here were verified in step 1.

## Commit

`README.md` — e.g. "Document the tableau-local-mcp start command in the README".
