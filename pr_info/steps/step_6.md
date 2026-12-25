# Step 6: docs — README and architecture

## LLM prompt

> Read `pr_info/steps/summary.md`, then implement `pr_info/steps/step_6.md` exactly: update
> `README.md` and `docs/architecture/architecture.md` for `--project-dir`, the path check, the
> context object and the `mcp-coder-utils` install. Docs only. One commit.

## WHERE

- `README.md`
- `docs/architecture/architecture.md`

## WHAT / HOW

README:

- **Configuration examples**: every client configuration passes
  `"args": ["--project-dir", "<folder with your workbooks>"]`. Add a note that existing client
  configurations stop working until `--project-dir` is added, and that the server only opens
  and writes files inside that folder.
- **"Absolute paths required" note** becomes: paths must lie inside the project folder;
  relative paths count from it; `..` and links leading outside are refused.
- **"Verify installation"** and the `python -m tableau_local_mcp` lines include
  `--project-dir <folder>`.
- **The four install lines** each name the GitHub URL of `mcp-coder-utils` in the same pip
  command. Without it, pip takes the older copy from PyPI.
  - `pip install . "mcp-coder-utils @ git+https://github.com/MarcusJellinghaus/mcp-coder-utils.git"`
  - the "run `pip install .` again" note, with the same addition
  - `pip install ".[dev]" "mcp-coder-utils @ git+..."`
  - `pip install -e . "mcp-coder-utils @ git+..."`
- **Project Structure**:
  - add the `tools/` folder at the repository root (`read_github_deps.py`: GitHub install
    specs for CI);
  - `state.py` becomes "Server context: project folder and caches".
- **Advice**: close the workbook in Tableau before Claude edits it. Tableau doesn't see the
  saved changes, and its own save would overwrite them.

`docs/architecture/architecture.md`:

- Core module list:
  - `state.py`: "the server context (`context`): project folder and caches, cleared in place, never rebound";
  - `workbook_io.py`: also "check paths against the project folder".
- Data flow:
  - Every file path from a caller passes `_check_path`, which uses `mcp-coder-utils`. It
    returns the one resolved path that is the key in all caches. Refused paths return
    `Error ...` text naming the project folder.
  - Modifying tools store their copy through `_store_workbook`.
  - The changed-on-disk check compares mtime and size.
  - Archive entries are extracted only through `ZipFile.extract`'s returned path.
- Rules:
  - The server reads and writes only inside `--project-dir`; temp folders are the exception.
  - Paths that are only written into workbook XML are not checked.

## ALGORITHM

None.

## DATA

None.

## TESTS

None. Slow or integration tests: none.
