# Step 4: Docs: `README.md`, `architecture.md`, `.claude/CLAUDE.md`

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_4.md`.
> Update the docs to the package layout: new paths, Python 3.11+, install with `pyproject.toml`
> extras, start with `tableau-local-mcp` or `python -m tableau_local_mcp`. Change only the lines
> listed here. Do not change `LICENSE`.

## WHERE

- `README.md`
- `docs/architecture/architecture.md`
- `.claude/CLAUDE.md`

## WHAT

### `README.md`

1. Python 3.11+ in all three places that say 3.10+:
   - badge: `Python-3.10+-blue` → `Python-3.11+-blue`
   - Prerequisites: `**Python 3.10+**` → `**Python 3.11+**`
   - Tech Stack: `**Python 3.10+** — server runtime` → `**Python 3.11+** — server runtime`
2. Clone URL: `https://github.com/MarcusJellinghaus/tableau-local-mcp.git`.
3. "3. Install the server": keep `pip install .` and the line about reinstalling after an update;
   add one line: for development (tests), `pip install ".[dev]"`.
4. "4. Verify installation": `tableau-local-mcp` (unchanged), plus `python -m tableau_local_mcp`
   as the equivalent start command.
5. "Run from the checkout" line becomes: To run from the checkout instead, use `pip install -e .`,
   then `python -m tableau_local_mcp`.
6. No `requirements.txt` and no `python server.py` lines remain.
7. "How It Works" diagram: first line ends with `src/tableau_local_mcp/server.py`; shift every
   line below it right by the same number of spaces so the `│` stays centred under the path and
   the box drawing stays aligned.
8. Project Structure tree:

   ```
   tableau-local-mcp/
   ├── src/tableau_local_mcp/
   │   ├── __init__.py     # Package marker
   │   ├── __main__.py     # Entry point: python -m tableau_local_mcp
   │   └── server.py       # MCP server with all 80 tools
   ├── tests/              # pytest suite
   ├── docs/               # Architecture notes
   ├── pyproject.toml      # Package metadata and dependencies
   ├── README.md           # This file
   ├── LICENSE             # MIT License
   └── .gitignore          # Python/OS gitignore
   ```

### `docs/architecture/architecture.md`

`Everything is in \`server.py\`` → `Everything is in \`src/tableau_local_mcp/server.py\``. No other
change.

### `.claude/CLAUDE.md`

- Line 5: `` `server.py` has over 9,000 lines. `` → `` `src/tableau_local_mcp/server.py` has over
  9,000 lines. ``
- "Code quality checks" section: replace "There is no test suite, formatter or CI yet, and mypy and
  ruff report many existing findings in `server.py`." with "Tests run with `run_pytest_check`;
  there is no formatter or linter yet. mypy and ruff report many existing findings in
  `src/tableau_local_mcp/server.py`." Keep the following sentence ("Don't fix or reformat ...").

## HOW

- Edit with `edit_file`, one targeted replacement per item.
- Afterwards search the three files for `server.py`, `3.10`, `requirements.txt`, `Evgenzh2007` and
  `python server.py`: every remaining `server.py` hit must be part of
  `src/tableau_local_mcp/server.py` or the tree entry under `src/tableau_local_mcp/`.
  The `Evgenzh2007` search is expected to match `.claude/CLAUDE.md:3` (the fork mention "It is a
  fork of `Evgenzh2007/tableau-local-mcp`"): that hit stays; do not edit or delete it.

## ALGORITHM

```
for each listed item: edit_file old -> new
realign diagram: count columns, shift lower lines uniformly
search for leftovers listed under HOW
```

## DATA

None.

## TESTS

- Test files to write or change: none (docs only).
- Slow / integration tests: none.
