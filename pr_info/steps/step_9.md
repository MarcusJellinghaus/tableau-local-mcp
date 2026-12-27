# Step 9: command `tableau-local-mcp check <files>` and the subcommand dispatch

Read `pr_info/steps/summary.md` first. Implements decisions 6, 14 and 15 (command side).

## LLM prompt

> Implement step 9 of `pr_info/steps/summary.md` as described in `pr_info/steps/step_9.md`:
> add `checks/command.py` with `run(argv) -> int`, the command dispatch in
> `__main__.py` that imports `server` only in server mode, and the docs. Tests first.
> One commit.

## WHERE

- New: `src/tableau_local_mcp/checks/command.py`.
- `src/tableau_local_mcp/__main__.py`: dispatch.
- New test: `tests/checks/test_check_command.py`.
- `README.md`: a section "Check workbooks from the command line" (usage, one line per
  finding, exit codes 0/1/2); the project-folder sentences (line ~224 and ~316) get "the
  `check` command reads any path you give it". The project structure lists `checks/`.
- `docs/architecture/architecture.md`: the rules "Nothing is printed … to stdout" and "The
  server reads and writes only inside `--project-dir`" get the exception for commands;
  one line on the dispatch in `__main__.py`.

## WHAT

```python
# __main__.py
_COMMANDS = {"check": "tableau_local_mcp.checks.command"}  # #126, #92 add theirs
def main(argv: list[str] | None = None) -> None

# checks/command.py
def run(argv: list[str]) -> int
def _check_one(given: str) -> int
```

## HOW

- `main`: `args = sys.argv[1:] if argv is None else argv`; if `args[0]` is in
  `_COMMANDS`, `importlib.import_module(...).run(args[1:])` and `sys.exit` with its
  code; else import `tableau_local_mcp.server` inside the function and call
  `server.main(args)`, which still requires `--project-dir`. The pyproject script entry
  stays `tableau_local_mcp.__main__:main`.
- `run`: its own `argparse` parser (`prog="tableau-local-mcp check"`, `files` with
  `nargs="+"`); usage errors exit 2 through argparse. Before printing,
  `sys.stdout.reconfigure(encoding="utf-8")` when `sys.stdout` is an
  `io.TextIOWrapper`.
- `_check_one`, paths printed as given:
  - missing / folder / not `.twb`/`.twbx` / `OSError` on reading → one line on stderr,
    return 2;
  - else print `f"{given}: {f.severity}: {line(f)}"` per finding (ungrouped) to stdout;
    return 1 if `problems(findings)` else 0.
- `run` handles every file and returns the highest code (2 > 1 > 0).

## ALGORITHM

```
args = parser.parse_args(argv)
code = 0
for given in args.files:
    code = max(code, _check_one(given))
return code
```

## DATA

Exit code: 0 clean or warnings only, 1 problems (a damaged zip or XML included), 2 usage
error or a file that is missing, a folder, of the wrong type or can't be opened.

## TESTS

`tests/checks/test_check_command.py` (in-process with `capsys`, except where noted):
- clean sample → 0, no output; warnings only (a missing live file) → 0 and the warning
  printed; a file only the server refuses → 0 and a `warning:` line;
- a damaged formula → 1 and one line per problem, the path as given;
- broken zip → 1;
- one bad and one missing file → 2, and the bad file's lines are still printed; missing
  first, then clean → 2 and the second file was handled;
- a folder, `.xlsx`, no arguments → 2;
- subprocess (`sys.executable -m tableau_local_mcp check <file>`, stdout a pipe): a
  sheet named with an emoji is printed as UTF-8 and the exit code is 1;
- subprocess: after `main(["check", <file>])` the module `tableau_local_mcp.server` is
  not in `sys.modules`;
- `main([])` exits 2 with the server's `--project-dir` usage error.

Slow or integration tests: the two subprocess tests in this file.
