# Step 4: The `fingerprint` command

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_4.md`) only.
Steps 1 to 3 are done: `find_fingerprints` and `strip_fingerprints` exist in `workbook_io.py`.
Write the tests first, then the code. One commit: tests, implementation, checks passing.

## WHERE

- New: `src/tableau_local_mcp/fingerprint_command.py`
- Modified: `src/tableau_local_mcp/__main__.py`: `_COMMANDS["fingerprint"] = "tableau_local_mcp.fingerprint_command"`
- Modified: `.importlinter`: add `fingerprint_command` to the layer `hyper_engine | worksheet_view | extract_values | fingerprint_command`
- New: `tests/test_fingerprint_command.py`

## WHAT

```python
def run(argv: list[str]) -> int:
    """`fingerprint check|strip <files...>`; a usage error exits 2 through argparse."""

def _one(command: str, given: str) -> int:
    """Handle one file; print its findings or its error line. Returns 0, 1 or 2."""
```

## HOW

- Model it on `src/tableau_local_mcp/checks/command.py`; import nothing from `checks` or `tools`.
- argparse with `prog="tableau-local-mcp fingerprint"` and `add_subparsers(dest="command", required=True)`. The subcommands `check` and `strip` each take `files` with `nargs="+"`. The descriptions state the exit codes.
- Reconfigure `sys.stdout` and `sys.stderr` to UTF-8 when they are a `TextIOWrapper`. A path that can't be encoded would otherwise end the run with exit code 1.
- Per file, before reading:
  - missing → `no such file`;
  - folder → `is a folder`;
  - suffix not `.twb`/`.twbx` (any case) → `is not a .twb or .twbx`;
  - each prints `{given}: {reason}` on stderr and returns 2.
- Reading or writing catches `(*_UNREADABLE, ValueError, EOFError, ToolFailure)` from `workbook_io`:
  - it prints `{given}: {reason}` on stderr and returns 2;
  - the reason is the `strerror` for an `OSError` that has one, else `str(error)` or the class name.
- `check`: prints `{given}: {name}` per finding on stdout; returns 1 if there are any, else 0.
- `strip`: prints `{given}: removed {n} fingerprint entries` when `n > 0`; returns 0.
- `run` returns the highest code of all files.

## ALGORITHM

```
args = parser.parse_args(argv); reconfigure stdout/stderr
code = 0
for given in args.files: code = max(code, _one(args.command, given))
return code
_one: reason check -> 2; try names = find (check) / n = strip (strip) except errors -> 2
      check: print names; return 1 if names else 0   strip: print if n; return 0
```

## DATA

- `run` returns `int` (0, 1 or 2).
- stdout lines: `<path as given>: <attribute or entry name>`.
- Never the ID values.

## TESTS

`tests/test_fingerprint_command.py`, calling `run([...])` with `capsys`, and once through `tableau_local_mcp.__main__.main(["fingerprint", ...])` (`SystemExit` code):

- **`check`:**
  - `SAMPLE` → 0 and no output;
  - a fingerprinted copy (`damage` + `fingerprint()`) → 1, 9 stdout lines, and `FINGERPRINT_ID` in neither stream.
- **`strip`:** every file passed to `strip` is a copy in `tmp_path`, including the clean file and the "another good file" below; no `strip` test runs on the tracked `SAMPLE`.
  - fingerprinted copy → 0, after which `check` → 0;
  - clean copy → 0, and the file is unchanged.
- **Both commands, each case → 2 with one stderr line, while another good file in the same call is still handled:**
  - a missing file;
  - a folder;
  - a `.txt`;
  - a damaged zip (bytes `b"not a zip"` in a `.twbx`);
  - broken XML in a `.twb`.
- **`strip` on a read-only fingerprinted file → 2.**
- **Usage errors → `SystemExit` 2:** no subcommand, an unknown subcommand, no files.

Slow or integration tests: none.
